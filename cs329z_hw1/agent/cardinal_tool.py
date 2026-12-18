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
from cs329z_hw1.pipelines import bm25,email_qa,digest

# 文档索引：search_docs 和 read_doc 共用一份。
# 懒加载：import 时不建，第一次调用工具时才建，之后一直复用
docs_index = None
MAX_CHARS = 3000  # 读取邮件和文档时，body 或 content 最多取这么多字符，避免太长。

def get_docs_index():
    global docs_index   # 要给模块级变量重新赋值，必须先声明 global
    if docs_index is None:
        docs_index = doc_tool.run_build_docs_index(data.load_docs())
    return docs_index

# ---- 十个工具函数 ----

#懒加载构建BM25索引
bm25_index = None
def get_bm25_index():
    global bm25_index
    if bm25_index is None:
        emailtexts = [data.email_text(email) for email in data.load_emails()]
        bm25_index = bm25.build_index(emailtexts) #
    return bm25_index

#懒加载构建邮件字典
email_dict = None
def get_email_dict():
    global email_dict
    if email_dict is None:
        emails = data.load_emails()
        email_dict = {email["id"]: email for email in emails}
    return email_dict


#返回email的信息内容而非score
def search_emails(query: str, k: int = 5) -> list[dict]:
    bm25_index = get_bm25_index()
    search_results = bm25.search(bm25_index, query, k)
    emails = data.load_emails()
    result = []
    for doc_id, _ in search_results:
        email = emails[doc_id]
        result.append({"email_id": email["id"], "from": email["from"], "to": email["to"], "date": email["date"], "subject": email["subject"], "body": email["body"][:500]})
    return result

#email_qa需要一个search_emails函数作为参数
def search_all_emails(query: str, k: int = 5) -> list[dict]:
    bm25_index = get_bm25_index()
    search_results = bm25.search(bm25_index, query, k)
    emails = data.load_emails()
    result = []
    for doc_id, _ in search_results:
        email = emails[doc_id]
        result.append(email)
    return result

def read_email(email_id: str) -> dict:
    if email_id not in get_email_dict():
        raise ValueError(f"Email with id {email_id} not found.")
    email = get_email_dict()[email_id]
    text = email["body"]
    if len(text) > MAX_CHARS:
        text = text[:MAX_CHARS] + "...(truncated)"
    result = {"email_id": email["id"], "from": email["from"], "to": email["to"], "date": email["date"], "subject": email["subject"], "body": text, "thread_id": email["thread_id"], "reply_to": email["reply_to"]}
    return result

def make_email_qa(config):
    """返回一个函数 answer_question(question: str) -> dict，给模型用。
    """
    def email_qa_tool(question: str) -> str:
        return email_qa.answer_question(question, search_all_emails, config.aux_lm)

    return email_qa_tool

def make_daily_digest(config):
    """返回一个函数 daily_digest(date: str) -> dict，给模型用。
    """
    def daily_digest(date: str) -> dict:
        return digest.digest_emails(data.emails_on(date), config.aux_lm)
    return daily_digest
    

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
        description=(
                "Keyword search (BM25) over the company email archive (about 26,000 emails, "
                "2001-06-01 to 2001-08-31). Use specific words likely to appear in the email: names, "
                "projects, sites, part numbers. Returns up to k matches, each with email_id, from, to, "
                "date, subject and only the first 500 characters of the body as a preview. "
                "To see the full email, call read_email with its email_id. "
                "If the results look off-topic, search again with different keywords."
            ),
        fn=search_emails,
    ))
    tools.append(cardinal_spec(
        name="read_email",
        description=(
            "Read one email by its email_id (like 'em-01234', as returned by search_emails). "
            "Returns from, to, date, subject, body, thread_id and reply_to. "
            "The body is cut at 3000 characters and ends with '...(truncated)' if it was longer. "
            "reply_to is the email_id of the message this one answers (or null); "
            "follow it, or search by subject, to trace a conversation."
        ),
        fn=read_email,
    ))
    tools.append(cardinal_spec(
        name="email_qa",
        description=(
            "Answer a factual question from the email archive with a multi-step search-and-read "
            "pipeline. Ask one complete, specific question. Returns {'answer', 'support'}: "
            "support is the list of email_ids the answer is based on; answer is null if the "
            "emails did not contain it. Check important answers with read_email on the support ids."
        ),
        fn=make_email_qa(config),
    ))
    tools.append(cardinal_spec(
        name="daily_digest",
        description=(
            "Produce the morning digest of all emails sent on one day: the urgent and important "
            "items, with routine and ignorable mail filtered out. date must be 'YYYY-MM-DD' "
            "(UTC), between 2001-06-01 and 2001-08-31. Slow: it classifies every email of that "
            "day (about 250), so call it once per day and reuse the result for follow-up questions."
        ),
        fn=make_daily_digest(config),
    ))
    tools.append(cardinal_spec(
        name="search_docs",
        description=(
            "Keyword search (BM25) over the company documents: policies, handbooks, announcements. "
            "Returns up to k matches, each with doc_id, title and a short snippet. "
            "Snippets are previews; call read_doc to read the passage. A later announcement can "
            "replace an older policy, so if results include an announcement or update on the same "
            "topic, read it and answer from the newest version."
        ),

        fn=search_docs,
    ))
    tools.append(cardinal_spec(
        name="read_doc",
        description=(
            "Read part of a document by doc_id (from search_docs), starting at start_line (default 1). "
            "Returns about 800 tokens: text, start_line, end_line and total_lines. "
            "If end_line < total_lines and you need more, call again with start_line = end_line + 1."
        ),
        fn=read_doc,
    ))
    tools.append(cardinal_spec(
        name="run_terminal",
        description=(
            "Run one shell command in a sandboxed workspace that contains emails.jsonl (the email "
            "archive, one JSON object per line) and docs/ (the company documents). "
            "Use it for counts, listings, filters and anything that needs exact numbers over many "
            "emails, e.g. with grep, wc, jq, sort, uniq or python3 -c. "
            "Each line of emails.jsonl has the fields: id, thread_id, reply_to, from, to, date, subject, body. "
            '`date` is a UTC timestamp like "2001-06-01T00:03:01Z"; `to` is a list; `reply_to` may be null. '
            "Only common text tools and python3 are allowed. Long output is cut in the middle, so "
            "count or summarize instead of printing everything. The user may deny a command; "
            "if so, do not repeat it, and try another way or explain what you could not do."
        ),

        fn=terminal.make_run_terminal(config)
    ))
    tools.append(cardinal_spec(
        name="remember",
        description=(
            "Save one fact the user told you, so it is available in future sessions "
            "(e.g. their name, role, preferences, a project they work on). Write it as a complete "
            "sentence that makes sense on its own. If the user corrects an earlier fact, save the "
            "corrected fact and say that it replaces the old one."
        ),

        fn=memory.MemoryStore(config.memory_dir).remember,
    ))
    tools.append(cardinal_spec(
        name="recall",
       description=(
            "Look up saved facts from earlier sessions that contain any word of the query. "
            "Returns matching facts, one per line, oldest first; if two facts conflict, the later "
            "one is the current one. Facts saved before this session are also listed at the end "
            "of the system prompt."
        ),
        fn=memory.MemoryStore(config.memory_dir).recall,
    ))
    tools.append(cardinal_spec(
        name="ask_user",
        description=(
            "Ask the user a short question and wait for the answer. Use it only when the request "
            "is missing a detail that only the user knows and that you cannot find in the "
            "documents or emails (which one they mean, a date, a name). Do not guess in that case. "
            "Do not use it to ask the user to look things up for you."
        ),
        # config.user.ask 是绑定方法，参数正好也叫 question，直接当 fn；没有用户就用兜底函数
        fn=config.user.ask if config.user is not None else ask_user
    ))
    return tools
