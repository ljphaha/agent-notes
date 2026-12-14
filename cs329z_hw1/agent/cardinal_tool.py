"""P8 cardinal：Cardinal agent 的默认工具箱（十个工具）。

每个工具就是一个普通的 Python 函数。registry 用 fn(**args) 调用它，
所以函数的参数名必须和 cardinal.py 里 CARDINAL_TOOLS 的 schema 一致，
可选参数要写默认值（k=5、start_line=1）。

各工具的状态：
  search_docs, read_doc                               P9 已完成：包一层 doc_tool，补上共用的文档索引
  run_terminal                                        P10 已完成：在 terminal.py 里用 make_run_terminal(config) 造
  remember, recall                                    P12 已完成：在 cardinal_tools(config) 里用 MemoryStore(memory_dir) 的方法
  ask_user                                            P13 已完成：有用户就用 config.user.ask，没有用户用下面的兜底函数
  search_emails, read_email, email_qa, daily_digest   用 Part 1 的代码包一层，现在是空壳

模型没给、工具又需要的东西，有两种补法：
  所有 session 都一样的（文档索引）→ 模块级变量 + 懒加载，大家共用一份
  每个 session 不同的（工作区、超时、记忆目录、用户）→ 在 cardinal_tools(config) 里现造：
      run_terminal 用闭包，remember / recall 用 MemoryStore 对象的绑定方法，
      ask_user 用 config.user 对象的绑定方法 ask
"""

from cs329z_hw1.cardinal import cardinal_spec
from cs329z_hw1.agent import doc_tool,terminal,memory
from cs329z_hw1 import data

# 文档索引：search_docs 和 read_doc 共用一份。
# 懒加载：import 时不建，第一次调用工具时才建，之后一直复用
docs_index = None

def get_docs_index():
    global docs_index   # 要给模块级变量重新赋值，必须先声明 global
    if docs_index is None:
        docs_index = doc_tool.run_build_docs_index(data.load_docs())
    return docs_index

# ---- 十个工具函数 ----



def search_emails(query: str, k: int = 5) -> list[dict]:
    raise NotImplementedError

def read_email(email_id: str) -> dict:
    raise NotImplementedError

def email_qa(question: str) -> str:
    raise NotImplementedError

def daily_digest(date: str) -> dict:
    raise NotImplementedError

def search_docs(query: str, k: int = 5) -> list[dict]:
    return doc_tool.run_search_docs(get_docs_index(), query, k)

def read_doc(doc_id: str, start_line: int = 1) -> dict:
    return doc_tool.run_read_doc(get_docs_index(), doc_id, start_line)

def ask_user(question: str) -> str:
    # 兜底：config.user 是 None（没有真人用户）时 ask_user 用这个函数。
    # 不能直接不登记 ask_user：tools=None 时十个工具都要在（P8 的测试）。
    # raise → registry 判 tool_error，模型知道这次没问成
    raise NotImplementedError


# ---- 组装工具箱 ----

def cardinal_tools(config) -> list:
    """返回十个 ToolSpec 的列表，AgentSession 在 tools=None 时用它。

    config 是这个 session 的设置，传给需要它的工具（run_terminal、remember / recall、ask_user）。

    cardinal_spec(名字, 描述, 函数) 造一个 ToolSpec：schema 和 read_only 来自 cardinal.py，
    描述是给模型看的（决定它什么时候调用哪个工具），函数传本身、不加括号。
    """
    tools = []
    tools.append(cardinal_spec(
        name="search_emails",
        description="Search emails by query and return top k results.",
        fn=search_emails,
    ))
    tools.append(cardinal_spec(
        name="read_email",
        description="Read an email by its ID and return its content.",
        fn=read_email,
    ))
    tools.append(cardinal_spec(
        name="email_qa",
        description="Answer a question based on the content of emails.",
        fn=email_qa,
    ))
    tools.append(cardinal_spec(
        name="daily_digest",
        description="Generate a daily digest of emails for a given date.",
        fn=daily_digest,
    ))
    tools.append(cardinal_spec(
        name="search_docs",
        description="Search documents by query and return top k results.",
        fn=search_docs,
    ))
    tools.append(cardinal_spec(
        name="read_doc",
        description="Read a document by its ID and return its content.",
        fn=read_doc,
    ))
    tools.append(cardinal_spec(
        name="run_terminal",
        description=(
            "The terminal includes emails and documents. The emails.jsonl has one email per line as a JSON object with the fields:\n"
            "id, thread_id, reply_to, from, to, date, subject, body.\n"
            '`date` is a UTC timestamp like "2001-06-01T00:03:01Z"; `to` is a list; `reply_to` may be null.\n'
            "Run a command in the terminal and return the output."
        ),
        fn=terminal.make_run_terminal(config)
    ))
    tools.append(cardinal_spec(
        name="remember",
        description="Remember a fact for future reference.",
        fn=memory.MemoryStore(config.memory_dir).remember,
    ))
    tools.append(cardinal_spec(
        name="recall",
        description="Recall facts based on a query.",
        fn=memory.MemoryStore(config.memory_dir).recall,
    ))
    tools.append(cardinal_spec(
        name="ask_user",
        description="Ask the user a question and return their response.",
        # config.user.ask 是绑定方法，参数正好也叫 question，直接当 fn；没有用户就用兜底函数
        fn=config.user.ask if config.user is not None else ask_user
    ))
    return tools
