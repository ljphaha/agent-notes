import json
from cs329z_hw1.types import ParsedResponse, ToolCall

OPEN = "<tool_call>"
CLOSE = "</tool_call>"
DECODER = json.JSONDecoder()

def format_tool_call(text: str, call: ToolCall) -> str:
    # 把一次调用写成文字，格式是：text + 换行 + <tool_call>{"name": ..., "args": ...}</tool_call>
    # text 可能是空字符串，所以最后整体 .strip()，去掉开头多出来的换行
    Text=json.dumps({"name": call.name, "args": call.args})
    Text=(text + "\n" + OPEN + Text + CLOSE).strip()
    return Text

def parse_response(text: str) -> ParsedResponse:
    # 从模型的一次回复里找出工具调用。永远不抛异常：出错时把原因放进 error 字段返回。
    start = text.find(OPEN)
    if start == -1:
        # 情况 A：没有 <tool_call> 标签 → 纯文字回复，没有调用，也没有出错
        return ParsedResponse(text=text.strip(), tool_call=None, error=None)

    before = text[:start]                  # 调用前面的文字
    json_start = start + len(OPEN)         # JSON 从这里开始

    # 用 raw_decode 读出一个完整的 JSON 值，end 是它结束的位置。
    # 它能分清引号里的 </tool_call>，所以参数里藏着标签也不会读错。
    try:
        obj, end = DECODER.raw_decode(text, json_start)
    except json.JSONDecodeError as e:
        # 情况 B：JSON 不完整或不合法（比如回复被截断了）
        return ParsedResponse(before.strip(), None, "JSON is invalid: " + str(e))

    # 检查形状：必须是 dict，name 是字符串，args 是 dict
    if not (isinstance(obj,dict) and isinstance(obj.get("name"),str) and isinstance(obj.get("args"), dict)):
        return ParsedResponse(before.strip(), None, "Tool call must contain a string name and an args object")

    name, args = obj["name"], obj["args"]

    # JSON 后面（跳过空白）必须紧跟 </tool_call>，否则当作没写完
    rest = text[end:].lstrip()
    if not rest.startswith(CLOSE):
        return ParsedResponse(before.strip(), None, "Missing closing tool call tag")

    # after 是 </tool_call> 后面剩下的文字；这里再出现 <tool_call>，就是第二个调用
    after = rest[len(CLOSE):]
    if OPEN in after:
        # 情况 C：一次回复里有两个调用 → 不允许
        return ParsedResponse(before.strip(), None, "Multiple tool calls are not allowed")

    # 情况 D：正好一个完整的调用。text 保留调用前后的文字
    return ParsedResponse((before + after).strip(), ToolCall(name, args), None)

#一段 prompt：列出每个工具的名字、描述和参数，再说明调用格式和规则（一次只能调用一个工具），最好附上一个例子。
def render_tools(schemas)->str:
    lines = ["You have access to the following tools:\n"]    
    for schema in schemas:
        lines.append(f"- **{schema['name']}**: {schema['description']}")
        lines.append(f"  Parameters: {json.dumps(schema['parameters'], indent=2)}\n")
    lines.append("To call a tool, use the following format:\n")
    lines.append(OPEN + '{"name": "<tool name>", "args": {"<parameter name>": <value>}}' + CLOSE)
    lines.append("You must call a tool each time you want to perform an action.\nOnly when writing " + OPEN + "..." + CLOSE + " counts as a tool call. You cannot perform any action without calling a tool.\n")
    lines.append("Tools are the only way to get information or take actions. If a listed tool can provide what the user asks for, call it. Do not say you cannot access it.\n"
                 "If the user asks you to run a specific tool, call it, even if you expect it to fail. Its error message is a useful result too.\n")
    lines.append("You can only call one tool at a time. If you want to call another tool, wait for the response first.\n")
    lines.append("Example of a tool call:")
    example_call = {
        "name": schemas[0]['name'],
        "args": {param: "example_value" for param in schemas[0]['parameters']['properties'].keys()}
    }
    lines.append(OPEN + json.dumps(example_call) + CLOSE)
    return "\n".join(lines)     
