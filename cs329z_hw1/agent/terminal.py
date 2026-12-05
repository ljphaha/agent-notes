"""P10 terminal：run_terminal 工具，让 agent 能自己写命令、在邮件库上做统计。

命令全部交给课程的沙箱 sandbox.run_terminal 执行（白名单、超时、不带环境变量），
这里不自己开 subprocess。工作区里有 emails.jsonl 和 docs/，由沙箱自动放好。
"""

from cs329z_hw1 import sandbox
from cs329z_hw1.cardinal import cardinal_spec
from cs329z_hw1 import tokens


def make_run_terminal(config):
    """工厂函数：用这个 session 的 config 造出 run_terminal 工具。

    registry 调用工具时只传模型给的 cmd，拿不到 config；每个 session 的工作区和超时
    又各不相同，不能放在全局变量里。所以在建 session 时调用这个工厂，
    让内层函数通过闭包记住 config。
    """
    # 观察策略：一次命令结果最多占 context_budget 的 1/5，
    # 给 system prompt（约 1000 token）和同一段对话里的好几次大输出都留出位置
    max_char = (config.context_budget // 5) * tokens.CHARS_PER_TOKEN

    def run_terminal_tool(cmd: str) -> str:
        # 1. 命令交给沙箱跑。沙箱不抛异常：超时、被拒绝都写在 result 的字段里
        result = sandbox.run_terminal(cmd, workspace=config.workspace, timeout=config.terminal_timeout)
        # 2. 不管成败，模型都要看到退出码、stdout、stderr
        shown = f"exit_code: {result.exit_code}\nstdout: {result.stdout}\nstderr: {result.stderr}"
        # 3. 太长就保留开头和结尾、去掉中间，保证每次调用模型的消息不超过 context_budget。
        #    tool_result 事件存的也是截断后的 shown，正是模型看到的内容
        if len(shown) > max_char:
            head = shown[:max_char // 2]
            tail = shown[-max_char // 2:]
            shown = f"{head}\n...\n{tail}"
        # 4. 被拒绝或超时时 exit_code 是 None，沙箱把原因写在 reason 里；放在截断之后，保证不会被截掉
        if result.reason:
            shown += f"\nreason: {result.reason}"
        # 5. 只有退出码 0 算成功：return → registry 判 ok；
        #    非 0、超时、被拒绝都 raise → registry 判 tool_error，异常消息原样交给模型
        if result.exit_code == 0:
            return f"Command '{cmd}' executed successfully. {shown}"
        else:
            raise RuntimeError(f"Command '{cmd}' failed. {shown}")

    return run_terminal_tool
