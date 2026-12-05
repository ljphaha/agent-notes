"""P8 cardinal：Cardinal agent 的默认工具箱（十个工具）。

每个工具就是一个普通的 Python 函数。registry 用 fn(**args) 调用它，
所以函数的参数名必须和 cardinal.py 里 CARDINAL_TOOLS 的 schema 一致，
可选参数要写默认值（k=5、start_line=1）。

现在大多是空壳（raise NotImplementedError），后面的题逐个填上：
  search_docs, read_doc                               P9
  run_terminal                                        P10
  remember, recall                                    P12
  ask_user                                            P13
  search_emails, read_email, email_qa, daily_digest   用 Part 1 的代码包一层
"""

from cs329z_hw1.cardinal import cardinal_spec
from cs329z_hw1.agent import doc_tool,terminal
from cs329z_hw1 import data

#懒加载建立文档索引，供search_docs和read_doc使用
docs_index = None

def get_docs_index():
    global docs_index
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


def remember(fact: str) -> None:
    raise NotImplementedError

def recall(query: str) -> list[str]:
    raise NotImplementedError

def ask_user(question: str) -> str:
    raise NotImplementedError


# ---- 组装工具箱 ----

def cardinal_tools(config) -> list:
    """返回十个 ToolSpec 的列表，AgentSession 在 tools=None 时用它。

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
        fn=remember,
    ))
    tools.append(cardinal_spec(
        name="recall",
        description="Recall facts based on a query.",
        fn=recall,
    ))
    tools.append(cardinal_spec(
        name="ask_user",
        description="Ask the user a question and return their response.",
        fn=ask_user,
    ))
    return tools
