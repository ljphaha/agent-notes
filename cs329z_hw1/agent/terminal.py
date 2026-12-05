from cs329z_hw1 import sandbox
from cs329z_hw1.cardinal import cardinal_spec
from cs329z_hw1 import tokens



# 在shown之前添加前后截断，防止预算爆了。实现一个终端运行工具,被拒绝给出reason,把reason返回给用户,超时返回超时信息,否则返回终端运行结果
def make_run_terminal(config):
    max_char =(config.context_budget //5) * tokens.CHARS_PER_TOKEN #每次输出的最大字符数，防止预算爆了
    def run_terminal_tool(cmd:str) ->str:
        result=sandbox.run_terminal(cmd,workspace=config.workspace,timeout=config.terminal_timeout)
        shown=f"exit_code: {result.exit_code}\nstdout: {result.stdout}\nstderr: {result.stderr}"
        if len(shown)>max_char:
            head=shown[:max_char//2]
            tail=shown[-max_char//2:]
            shown=f"{head}\n...\n{tail}"
        if result.reason:
            shown+=f"\nreason: {result.reason}"
        if result.exit_code == 0:
            return f"Command '{cmd}' executed successfully. {shown}"
        else:
            raise RuntimeError(f"Command '{cmd}' failed. {shown}")

    return run_terminal_tool 
    