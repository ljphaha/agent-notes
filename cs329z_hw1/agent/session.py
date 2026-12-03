from cs329z_hw1.types import AgentResult
from cs329z_hw1.agent import protocol
from cs329z_hw1.agent.registry import ToolRegistry
from cs329z_hw1.llm import OutputTruncated
from cs329z_hw1 import tokens

SystemPrompt = """You are a helpful assistant that can call tools to answer questions. """

class AgentSession:
    def __init__(self, lm,tools: ToolRegistry, config):
        self.lm = lm
        self.tools = tools
        self.config = config
        self.transcript = []
        self.registry=ToolRegistry(tools)
        self.message=[{"role": "system", "content": SystemPrompt + protocol.render_tools(self.registry.schemas())}]


    def send(self, user_message: str) -> AgentResult:
        """Send a message to the agent and return the result."""
        token_used=0
        malformed_count=0
        self.message.append({"role": "user", "content": user_message})
        self.transcript.append({"type": "user", "content": user_message})

        for _ in range(self.config.max_turns):
            # 1. 把 transcript 和 user_message 发给模型，得到模型的 raw_reply
            if token_used >= self.config.token_budget:
                return AgentResult(
                    text="Token budget exceeded",
                    status="token_budget",
                    transcript=self.transcript.copy(),
                )
            try:
                raw_reply = self.lm(self.message)
            except OutputTruncated as e:
                malformed_count += 1
                raw_reply = e.text
                self.transcript.append({"type": "error", "content": f"Model output truncated and it is not empty: {e}"})
                self.message.append({"role": "user", "content": f"Model output truncated and write a new shorter message"})
                continue
            self.message.append({"role": "assistant", "content": raw_reply})
            self.transcript.append({"type": "assistant", "content": raw_reply})
            token_used += tokens.count_message_tokens(self.message)

            # 2. 用 parse_response 解析 raw_reply，得到 ParsedResponse
            parsed_response = protocol.parse_response(raw_reply)
            text = parsed_response.text
            if len(text) == 0:
                text = "(no text)"
            # 3. 如果有 error，malformed_count += 1，并把 error 放进 transcript 里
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
            # 4. 如果有 tool_call，执行它，并把结果发回模型继续对话
            if parsed_response.tool_call is not None:
                tool_call = parsed_response.tool_call
                self.transcript.append(
                    {"type": "tool_call", "name": tool_call.name, "args": tool_call.args}
                )
                tool_result = self.registry.execute(tool_call.name, tool_call.args)
                self.transcript.append(
                    {
                        "type": "tool_result",
                        "name": tool_call.name,
                        "status": tool_result.status,
                        "content": tool_result.content,
                    }
                )
                self.message.append(
                    {
                        "role": "user",
                        "content": f"Tool '{tool_call.name}' returned: {tool_result.content}",
                    }
                )
                # 5. 如果工具调用返回的status是 “unknown_tool” 或 “invalid_args”,malformed_count += 1，并把错误信息放进 transcript 和 message 里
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

            # 5. 没有工具调用，说明模型给出了最终答案 → 返回 AgentResult("done")
            return AgentResult(
                text=text,
                status="done",
                transcript=self.transcript.copy(),
            )
        return AgentResult(
            text="Stopped after max turns",
            status="max_turns",
            transcript=self.transcript.copy(),
        )

    def set_mode(self, mode: str)-> None:
        """Set the agent's mode to either "confirm" or "auto"."""
        self.config.mode = mode