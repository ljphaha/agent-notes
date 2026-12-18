"""P5 registry：工具注册表。存所有工具，检查模型给的调用合不合法，执行并把结果包成 ToolResult。

session 只管调用 execute，拿回一个 status（ok / unknown_tool / invalid_args / tool_error）
和一段给模型看的 content；工具出什么错都不会让 session 崩掉。
"""
from jsonschema import Draft202012Validator, ValidationError
from cs329z_hw1.types import ToolResult

class ToolRegistry:
    def __init__(self,tools):
        # 名字 → ToolSpec。按名字查最快；session 也用它查某个工具的 read_only（P13）
        self.tool={}
        for tool in tools:
            self.tool[tool.name] = tool


    def schemas(self)->list[dict]:
        """每个工具一个 {"name", "description", "parameters"}，交给 render_tools 写进 system prompt。

        只给模型看这三样：fn 和 read_only 是程序内部用的，模型不需要知道。
        """
        schemas = []
        for tool in self.tool.values():
            schemas.append({"name": tool.name, "description": tool.description, "parameters": tool.parameters})
        return schemas

    def validate(self, name: str, args: dict):
        """检查一次调用：合法返回 None，不合法返回说明原因的 ToolResult。

        session 在审批前也会单独调用它（P13）：不合法的调用不该拿去问用户。
        """
        # 1. 名字不存在：模型编了一个没有的工具
        if name not in self.tool:
            return ToolResult("unknown_tool", f"Tool '{name}' is not registered.")
        # 2. 用这个工具的 JSON Schema 检查参数：缺参数、类型不对都会在这里被拦下，
        #    e.message 说明错在哪，模型看了能自己改
        spec=self.tool[name]
        validator=Draft202012Validator(spec.parameters)
        try:
            validator.validate(args)
            return None
        except ValidationError as e:
            return ToolResult("invalid_args", f"Invalid arguments for tool '{name}': {e.message}")




    def execute(self, name: str, args: dict) -> ToolResult:
        """检查并执行一次调用，返回 ToolResult。永远不抛异常。"""
        # 1. 先检查，不合法就不执行，直接把原因返回
        validation_result = self.validate(name, args)
        if validation_result != None:
            return validation_result
        # 2. 用模型给的参数调用工具函数。返回值统一转成字符串，因为它要放进给模型的消息里；
        #    工具抛的任何异常都接住，变成 tool_error，异常消息交给模型
        try:
            result = self.tool[name].fn(**args)
            return ToolResult("ok", str(result))
        except Exception as e:
            return ToolResult("tool_error", f"Tool '{name}' raised an error: {e}")

