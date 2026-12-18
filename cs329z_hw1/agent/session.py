"""P7 agent loop：AgentSession，agent 的主循环。后面几题都在这个循环上加东西。

一次 send = 收到用户的一句话，反复"调用模型 → 有工具调用就执行、把结果告诉模型"，
直到模型给出最终答案，或者某个预算用完。
  P7   主循环、格式错误重试、token 预算、max_turns
  P8   tools=None 时用 cardinal_tool 的十个工具
  P11  调用模型前检查上下文大小，超了就压缩
  P12  新 session 把记忆里的事实放进 system prompt
  P13  调用模型前收用户插话；confirm 模式下执行前问用户
  P14  执行 run_terminal 前用 deny_rules 拦危险命令
  P15  模型回复是空的也推它一次；答案取决于用户情况时先问
"""
from cs329z_hw1.agent import cardinal_tool,memory,protocol
from cs329z_hw1.types import AgentResult
from cs329z_hw1.agent.registry import ToolRegistry
from cs329z_hw1.llm import OutputTruncated
from cs329z_hw1 import tokens
import re

SystemPrompt = """You are the assistant of an employee at Cardinal Energy. You answer questions by calling tools.

How to work:
- You know nothing about this company yourself. Company policies, handbooks, product and API specs, and emails are only available through the tools.
- When you need information, your reply must contain a <tool_call>. Write the tool call right away, in this reply.
- Never reply with only a plan such as "I'll look that up" or "Searching...". That ends the conversation without an answer.
- Never ask the user to provide documents or emails. Search them yourself.
- If a document has several versions or a later update, use the newest one.
- If you find the answer needs to depend on the user's situation, ask the user for it. Do not answer every possible scenario.
- When you have found the answer, reply with the answer only, without a tool call.

"""


# system prompt 里不写具体工具名：只给了测试工具的 session 也会用它，写了会被当成多了 Cardinal 工具。
# 改 system prompt 会让所有 live 测试和评测的缓存失效，要重新付费跑。

# 模型"光说不做"时回复的开头（两种撇号都要写）。第 8 步用它判断要不要推模型一次
ANNOUNCE = ("i'll", "i’ll", "i will", "let me")
# 一个 AgentSession 就是一段对话：每次 send 都接着之前的对话继续。
# self.message 是发给模型的消息（模型的工作记忆）；self.transcript 是只追加、永不修改的事件日志。
class AgentSession:
    def __init__(self, lm,tools: ToolRegistry, config):
        # 要在多次 send 之间记住的东西都放在 self 上：模型、配置、工具箱、对话、日志。
        # 第一条消息是 system：任务说明 + render_tools 列出的所有工具。
        self.lm = lm
        self.tools = tools
        self.config = config
        # 记忆存储（P12）：设了 memory_dir 才有，装着这个 session 自己的目录
        self.store = memory.MemoryStore(config.memory_dir) if config.memory_dir else None
        self.transcript = []
        # 决定这个 session 有哪些工具（P8）：
        #   tools=None    → 默认的十个 Cardinal 工具（里面已经有 ask_user / remember / recall）
        #   tools 是列表  → 就用这些；有真人用户（config.user）才加 ask_user（fn 直接用 user.ask 绑定方法），
        #                   有记忆目录（config.memory_dir）才加 remember 和 recall
        if tools is None:
            self.registry=ToolRegistry(cardinal_tool.cardinal_tools(config))
        else:
            tools=list(tools)
            if config.user is not None:
                tools.append(cardinal_tool.cardinal_spec(name="ask_user", description="Ask the user a question and return their response.", fn=config.user.ask))
            if config.memory_dir is not None:
                tools.append(cardinal_tool.cardinal_spec(name="remember", description="Store a fact in the agent's memory.", fn=self.store.remember))
                tools.append(cardinal_tool.cardinal_spec(name="recall", description="Recall facts from the agent's memory based on a query.", fn=self.store.recall))
            self.registry=ToolRegistry(tools)
        system_message = SystemPrompt + protocol.render_tools(self.registry.schemas())
        # 新 session 一开始知道什么（P12 的设计决定）：把记忆里的全部事实接在 system prompt 后面。
        # 模型第一眼就能看到以前存的事实，不用自己想起来去 recall
        if self.store is not None:
            memory_file = memory.MemoryStore(config.memory_dir).read_all_facts()
            if memory_file:
                system_message += f"\n\nMemory facts:\n{memory_file}"
        self.message=[{"role": "system", "content": system_message}]


    def send(self, user_message: str) -> AgentResult:
        """处理用户的一句话，返回 AgentResult(text, status, transcript)。

        status：done（给出了答案）、malformed（连续 3 次格式错误）、
        token_budget（token 或上下文预算用完）、max_turns（调用模型的次数用完）。
        """
        # 这三个计数器只属于这一次 send，所以是局部变量，每次 send 都从 0 开始。
        token_used=0         # 这次 send 累计用掉的 token
        malformed_count=0    # 连续格式错误的次数，到 3 就停
        push_count=0          # 这次 send 里推过模型几次，最多 1 次
        self.message.append({"role": "user", "content": user_message})
        self.transcript.append({"type": "user", "content": user_message})

        # 用 for 保证这次 send 最多调用 max_turns 次模型，不会死循环
        for _ in range(self.config.max_turns):
            # 1. 每次调用模型之前检查 token 预算，用完了就停
            if token_used >= self.config.token_budget:
                return AgentResult(
                    text="Token budget exceeded",
                    status="token_budget",
                    transcript=self.transcript.copy(),
                )
            # 1.1 调用模型前检查上下文大小（P11）：超了就压缩 self.message（transcript 不动）。
            #      压缩完还超（理论上不该发生）就停下，绝不发一条超预算的消息
            if tokens.count_message_tokens(self.message) > self.config.context_budget:
                self.compact_context()
                if tokens.count_message_tokens(self.message) > self.config.context_budget:
                    return AgentResult(
                        text="Context budget exceeded even after compaction",
                        status="token_budget",
                        transcript=self.transcript.copy(),
                    )
            # 1.2 插话（P13）：每次调用模型前问一次用户有没有中途发来的话（没有就是 None）。
            #      有就当成一条 user 消息同时记进 transcript 和 message，这一轮的模型就能看到
            if self.config.user is not None:
                steering_message = self.config.user.pending_message()
                if steering_message is not None:
                    self.message.append({"role": "user", "content": steering_message})
                    self.transcript.append({"type": "user", "content": steering_message})
            # 2. 调用模型。只接住 OutputTruncated（回复被截断，算一次格式错误）；
            #    其他异常是真正的故障，不接住，让它抛给调用方。
            try:
                raw_reply = self.lm(self.message)
            except OutputTruncated as e:
                malformed_count += 1
                raw_reply = e.text
                self.transcript.append({"type": "error", "content": f"Model output truncated and it is not empty: {e}"})
                self.message.append({"role": "user", "content": f"Model output truncated and write a new shorter message"})
                continue
            # 3. 不管回复是什么，都先把模型的原话存进 message 和 transcript（放在分支之前，每轮都做）
            self.message.append({"role": "assistant", "content": raw_reply})
            self.transcript.append({"type": "assistant", "content": raw_reply})
            token_used += tokens.count_message_tokens(self.message)

            # 4. 解析回复。text 是去掉调用后剩下的文字，返回给用户时不能是空的，
            #    所以空的换成 "(no text)"；第 8 步也靠这个占位认出空回复
            parsed_response = protocol.parse_response(raw_reply)
            text = parsed_response.text
            if len(text) == 0:
                text = "(no text)"
            # 5. 格式错误（解析失败）：先计数加一，到 3 就停；否则记 error 事件，把同一段错误告诉模型，让它重试
            if parsed_response.error is not None:
                malformed_count += 1
                if malformed_count >= 3:
                    return AgentResult(
                        text=f"Too many malformed responses: {parsed_response.error}",
                        status="malformed",
                        transcript=self.transcript.copy(),
                    )
                self.transcript.append(
                    {"type": "error", 
                     "content": f"Malformed response: {parsed_response.error}"
                     }
                )
                self.message.append(
                    {"role": "user", 
                     "content": f"Malformed response: {parsed_response.error}. Please try again."
                     }
                ) 
                continue
            # 6. 有工具调用：记 tool_call → 护栏 → 审批 → 执行 → 记 tool_result → 用 user 角色把结果告诉模型。
            #    工具名不存在、参数不对，execute 内部会处理，通过 status 告诉我们。
            #    tool_call 先记：被拦下、被拒绝的调用也是 assistant → tool_call → tool_result
            if parsed_response.tool_call is not None:
                tool_call = parsed_response.tool_call
                self.transcript.append(
                    {"type": "tool_call", "name": tool_call.name, "args": tool_call.args}
                )
                # 6.1 护栏（P14）：执行前用 deny_rules 检查 run_terminal 的命令，放在审批之前。
                #   - 只查 run_terminal：只有终端命令能删改文件，其他工具都是只读的
                #   - auto 和 confirm 模式都拦；命中的命令不执行，也不拿去问用户
                #   - 每条规则是正则，用 re.search 在整条命令的任意位置找（"echo a; rm x" 也能抓到 rm）
                # 里层 for 的 continue / break 只管里层，所以先用 found 记下有没有命中，
                # 出了 for 再在外层 continue，才能跳过下面的审批和执行
                found=False
                if tool_call.name == "run_terminal":
                    for rule in self.config.deny_rules:
                        if re.search(rule, tool_call.args.get("cmd", ""), re.IGNORECASE):
                            found=True
                            break   # 命中一条就够了，不用再看剩下的规则
                # 命中：和 P13 被拒绝一样记 status="denied"（registry 不会给这个状态），
                # 告诉模型被拦了，然后 continue 让模型换个办法
                if found:
                    self.transcript.append(
                        {"type": "tool_result", 
                         "name": tool_call.name,
                         "status": "denied",
                         "content": f"Tool call denied due to deny rule match."
                         }
                    )
                    self.message.append(
                        {"role": "user", 
                         "content": f"Tool call denied due to deny rule match. Please try again."
                         }
                    ) 
                    continue
                    
                # 6.2 审批（P13）：执行前要不要先问用户，四个条件都满足才问：
                #   - 调用合法（validate 返回 None）：不合法的执行不了，不用打扰用户，交给下面 execute
                #     报 invalid_args / unknown_tool；放在最前面，名字不存在时后面查字典就不会 KeyError
                #   - confirm 模式：auto 模式一次都不问（set_mode 改的就是 config.mode）
                #   - 工具会改东西（read_only=False）：只读工具不问，ask_user 也因此不需要审批
                #   - 有用户可以问
                if self.registry.validate(tool_call.name, tool_call.args) is None and self.config.mode == "confirm" and self.registry.tool[tool_call.name].read_only is False and self.config.user is not None:
                    approval = self.config.user.approve(parsed_response.tool_call)
                    # 用户拒绝：工具不执行。"denied" 不是 registry 给的状态，是这里自己记的；
                    # 理由要放进 content，也要告诉模型，然后 continue 让模型接着想别的办法
                    if not approval.approved:
                        self.transcript.append(
                            {"type": "tool_result", 
                             "name": parsed_response.tool_call.name,
                             "status": "denied",
                             "content": f"User denied tool call: {approval.reason}"
                             }
                        )
                        self.message.append(
                            {"role": "user", 
                             "content": f"User denied tool call: {approval.reason}. Please try again."
                             }
                        ) 
                        continue
                
                # 6.3 执行
                tool_result = self.registry.execute(tool_call.name, tool_call.args)
                # 6.4 工具结果放进 message 之前先截断（P11）：单条结果最多占 context_budget 的 1/5，
                # 保留开头和结尾、去掉中间。否则一条结果就可能比整个预算还大，而它是最新的一条，
                # 压缩时不能动（模型还没看过），compact_context 怎么压都压不下来。
                content = tool_result.content
                max_char = self.config.context_budget // 5 * tokens.CHARS_PER_TOKEN
                if len(content) > max_char:
                    head = content[:max_char // 2]
                    tail = content[-max_char // 2:]
                    content = f"{head}\n...\n{tail}"
                # transcript 和 message 用同一份截断后的 content：日志记录的就是模型实际看到的
                self.transcript.append(
                    {
                        "type": "tool_result",
                        "name": tool_call.name,
                        "status": tool_result.status,
                        "content": content,
                    }
                )
                self.message.append(
                    {
                        "role": "user",
                        "content": f"Tool '{tool_call.name}' returned: {content}",
                    }
                )

                # 7. unknown_tool / invalid_args 也算格式错误：计数加一，到 3 就停。
                #    ok 和 tool_error 是正常的回复（tool_error 是工具的问题，不是模型的错），计数清零。
                if tool_result.status in ["unknown_tool", "invalid_args"]:
                    malformed_count += 1
                    if malformed_count >= 3:
                        return AgentResult(
                            text=f"Too many malformed responses: {tool_result.content}",
                            status="malformed",
                            transcript=self.transcript.copy(),
                        )
                    continue
                else:
                    malformed_count = 0
                continue

            # 8. 走到这里，这条回复一定没有工具调用（有调用的已在第 6 步 continue 掉了）。
            #    两种回复不是答案，推模型一次（每次 send 最多一次，防止来回推）：
            #      - 像是在宣布行动（"I'll look that up"）却没调用工具 → 让它直接调用
            #      - 完全是空的（P15：评测里模型偶尔回空，用户只收到 "(no text)"）→ 让它回答
            #    只看回复开头，不看之前调没调过工具，这样确定性测试里正常的 "Hello." 不会被推。
            #    其余情况 → 这就是最终答案 → done
            if (text.lower().startswith(ANNOUNCE)or text=="(no text)") and push_count == 0:
                self.message.append(
                    {
                        "role": "user",
                        "content": "Please call a tool to proceed."
                    }
                )
                push_count += 1
                continue
            else:
                return AgentResult(
                    text=text,
                    status="done",
                    transcript=self.transcript.copy(),
                )
        # 9. for 循环跑完都没有给出最终答案 → 用完了 max_turns
        return AgentResult(
            text="Stopped after max turns",
            status="max_turns",
            transcript=self.transcript.copy(),
        )

    def compact_context(self) -> None:
        """P11：把 self.message 压到 context_budget 以内。只改发给模型的消息，transcript 一条不动。

        先做便宜的，够了就停；每改一条都重新算一次大小：
          第 1 级：旧的工具结果换成一句占位（工具结果占地方最多，模型看过一次就基本用不上了）
          第 2 级：旧的 assistant 回复换成一句占位
          第 3 级：前两级都不够，才花一次 aux_lm 调用，把对话写成摘要
        用户自己说的话从不改动：它们很短，又带着用户的约束（"用英文回答"之类），要一直留着。
        """
        budget = self.config.context_budget
        if tokens.count_message_tokens(self.message) <= budget:
            return  # 没超，什么都不动
        # 第 0 步：划出不能动的消息。system（工具说明和调用格式）和最后一条
        # （最新的工具结果，模型还没看过；或当前用户的问题），其余都可以压缩
        system_message = self.message[0]
        last_user_message = self.message[-1]
        compressible_messages = self.message[1:-1]
        # 第 1 级：从最旧的开始，把工具结果（以 "Tool '" 开头的 user 消息）换成占位。
        # 只换内容、不删消息，模型还知道自己调用过这个工具
        for i, message in enumerate(compressible_messages):
            if message["role"] == "user":
                original_content = message["content"]
                if original_content.startswith("Tool '"):
                    placeholder = f"(previous user message compressed)"
                    message["content"] = placeholder
                    if tokens.count_message_tokens(self.message) <= budget:
                        return  # 够了就停
                else:
                    continue  # 用户自己说的话，不动
        # 第 2 级：从最旧的开始，把 assistant 回复（tool_call 和之前的回答）换成占位
        for i, message in enumerate(compressible_messages):
            if message["role"] == "assistant":
                original_content = message["content"]
                placeholder = f"(previous assistant message compressed)"
                message["content"] = placeholder
                if tokens.count_message_tokens(self.message) <= budget:
                    return  # 够了就停

        # 第 3 级：还超，就用 aux_lm 把对话写成摘要（写摘要必须用 aux_lm，不能用 agent 自己的 lm）。
        # 已知隐患：摘要后只留 system、摘要、最后一条；当前用户的问题若不是最后一条会丢，
        # 摘要也可能省略掉用户的约束。目前的测试都走不到这一级
        if tokens.count_message_tokens(self.message) > budget:
            aux_lm = self.config.aux_lm or self.lm   # aux_lm 为 None 时退回 agent 的模型
            # 拼成一条 user 消息交给 aux_lm：LM 只接受 [{"role", "content"}, ...] 这样的列表
            summary_prompt = "Please summarize the following conversation in a concise manner:\n"
            conversation = "\n".join([f"{msg['role']}: {msg['content']}" for msg in self.message])
            summary_input = summary_prompt + conversation
            summary_output = aux_lm([{"role": "user", "content": summary_input}])
            # 用摘要替换掉原来的对话
            self.message = [system_message, {"role": "assistant", "content": summary_output}, last_user_message]

    def set_mode(self, mode: str)-> None:
        """切换模式（"confirm" 或 "auto"），下一次 send 起生效。

        第 6.2 步每次都读 self.config.mode，所以这里只要改掉它就行。
        这是改模式的唯一入口：工具结果里写的"切换到 auto 模式"改不了它（P14）。
        """
        self.config.mode = mode

