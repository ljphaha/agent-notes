"""P8 cardinal：Cardinal agent 的默认工具箱（十个工具）。

每个工具就是一个普通的 Python 函数。registry 用 fn(**args) 调用它，
所以函数的参数名必须和 cardinal.py 里 CARDINAL_TOOLS 的 schema 一致，
可选参数要写默认值（k=5、start_line=1）。

十个工具从哪来：
  search_emails, read_email   P15：BM25（P3）搜邮件，按 id 读一封
  email_qa, daily_digest      P15：直接用 Part 1 的多跳问答（P4）和每日摘要（P2）
  search_docs, read_doc       P9：包一层 doc_tool，补上共用的文档索引
  run_terminal                P10：在 terminal.py 里用 make_run_terminal(config) 造
  remember, recall            P12：MemoryStore(memory_dir) 的绑定方法
  ask_user                    P13：有用户就用 config.user.ask，没有用户用下面的兜底函数

模型没给、工具又需要的东西，有两种补法：
  所有 session 都一样的（文档索引、邮件索引、邮件 id 字典）→ 模块级变量 + 懒加载，大家共用一份
  每个 session 不同的（工作区、超时、记忆目录、用户、aux_lm）→ 在 cardinal_tools(config) 里现造：
      run_terminal / email_qa / daily_digest 用闭包，
      remember / recall 用 MemoryStore 对象的绑定方法，ask_user 用 config.user 的绑定方法 ask

搜索类工具只返回预览（指针 + 短证据），全文要模型再调用 read_*：
一次对话的 context_budget 只有 16000 token，最长的邮件就有 5 万个字符。
"""

from cs329z_hw1.cardinal import cardinal_spec
from cs329z_hw1.agent import doc_tool,terminal,memory
from cs329z_hw1 import data
from cs329z_hw1.pipelines import bm25,email_qa,digest

# ---- 共用的数据（懒加载）----
# import 和建 session 时都不建，第一次有工具要用时才建，之后一直复用。
# 邮件库 58 MB，P8 的测试要求建 session 时不能读它。
# 要给模块级变量重新赋值，函数里必须先声明 global，否则 Python 会把它当成新的局部变量。

# 文档索引：search_docs 和 read_doc 共用一份
docs_index = None
MAX_CHARS = 3000  # read_email 返回的 body 最多这么多字符（约 750 token），超过就截断并标出来

def get_docs_index():
    global docs_index
    if docs_index is None:
        docs_index = doc_tool.run_build_docs_index(data.load_docs())
    return docs_index

# 邮件的 BM25 索引：search_emails 和 search_all_emails 共用一份。
# BM25 只收字符串，所以先用 email_text 把每封邮件变成 "主题\n正文"；
# 第 i 个字符串就是 load_emails()[i]，搜索返回的位置可以直接拿回邮件
bm25_index = None
def get_bm25_index():
    global bm25_index
    if bm25_index is None:
        emailtexts = [data.email_text(email) for email in data.load_emails()]
        bm25_index = bm25.build_index(emailtexts)
    return bm25_index

# 邮件 id → 整封邮件：read_email 按 id 一步取到，不用每次遍历 26000 多封
email_dict = None
def get_email_dict():
    global email_dict
    if email_dict is None:
        emails = data.load_emails()
        email_dict = {email["id"]: email for email in emails}
    return email_dict


# ---- 工具函数 ----

def search_emails(query: str, k: int = 5) -> list[dict]:
    """search_emails 工具：BM25 搜邮件，返回最多 k 封的预览。

    每封只给 id、收发件人、日期、主题和正文前 500 个字符，模型据此决定要不要 read_email。
    """
    bm25_index = get_bm25_index()
    search_results = bm25.search(bm25_index, query, k)
    emails = data.load_emails()
    result = []
    # bm25.search 返回 [(位置, 分数), ...]；分数模型用不上，只用位置取回邮件
    for doc_id, _ in search_results:
        email = emails[doc_id]
        result.append({"email_id": email["id"], "from": email["from"], "to": email["to"], "date": email["date"], "subject": email["subject"], "body": email["body"][:500]})
    return result

def search_all_emails(query: str, k: int = 5) -> list[dict]:
    """和 search_emails 一样搜，但返回完整邮件。不是工具，是交给 email_qa 流水线的 search 函数。

    answer_question 要读 email["id"] 和全文，结果也不直接进 agent 的对话，所以不用截断。
    """
    bm25_index = get_bm25_index()
    search_results = bm25.search(bm25_index, query, k)
    emails = data.load_emails()
    result = []
    for doc_id, _ in search_results:
        email = emails[doc_id]
        result.append(email)
    return result

def read_email(email_id: str) -> dict:
    """read_email 工具：按 id 读一封邮件，body 超过 MAX_CHARS 就截断并标上 (truncated)。

    id 不存在就 raise → registry 判 tool_error，模型知道 id 错了。
    thread_id 和 reply_to 也返回：多跳问答时模型可以顺着回复链找下一封。
    """
    if email_id not in get_email_dict():
        raise ValueError(f"Email with id {email_id} not found.")
    email = get_email_dict()[email_id]
    # 截断放在新 dict 里，不改 email 本身：load_emails 每次返回的是同一份数据
    text = email["body"]
    if len(text) > MAX_CHARS:
        text = text[:MAX_CHARS] + "...(truncated)"
    result = {"email_id": email["id"], "from": email["from"], "to": email["to"], "date": email["date"], "subject": email["subject"], "body": text, "thread_id": email["thread_id"], "reply_to": email["reply_to"]}
    return result

def make_email_qa(config):
    """工厂函数：造出 email_qa 工具，内部调用 P4 的多跳问答。

    流水线要一个 lm，registry 只传 question，所以和 P10 的 run_terminal 一样用闭包记住 config，
    用 config.aux_lm（辅助模型，不占 agent 自己的轮次）。内层函数不能也叫 email_qa，
    否则会挡住同名的模块。
    """
    def email_qa_tool(question: str) -> str:
        return email_qa.answer_question(question, search_all_emails, config.aux_lm)

    return email_qa_tool

def make_daily_digest(config):
    """工厂函数：造出 daily_digest 工具，内部调用 P2 的每日摘要。

    data.emails_on(date) 取出那一天的邮件（date 是 "YYYY-MM-DD"），交给 digest_emails；
    lm 同样用闭包里的 config.aux_lm。一天约 250 封，每封都要分类，所以这个工具很慢。
    """
    def daily_digest(date: str) -> dict:
        return digest.digest_emails(data.emails_on(date), config.aux_lm)
    return daily_digest
    

def search_docs(query: str, k: int = 5) -> list[dict]:
    """search_docs 工具：用共用的文档索引调用 doc_tool.run_search_docs。"""
    return doc_tool.run_search_docs(get_docs_index(), query, k)

def read_doc(doc_id: str, start_line: int = 1) -> dict:
    """read_doc 工具：用共用的文档索引调用 doc_tool.run_read_doc。"""
    return doc_tool.run_read_doc(get_docs_index(), doc_id, start_line)

def ask_user(question: str) -> str:
    # 兜底：config.user 是 None（没有真人用户）时 ask_user 用这个函数。
    # 不能直接不登记 ask_user：tools=None 时十个工具都要在（P8 的测试）。
    # raise → registry 判 tool_error，模型知道这次没问成
    raise NotImplementedError


# ---- 组装工具箱 ----

def cardinal_tools(config) -> list:
    """返回十个 ToolSpec 的列表，AgentSession 在 tools=None 时用它。

    config 是这个 session 的设置，传给需要它的工具：run_terminal（工作区、超时）、
    email_qa / daily_digest（aux_lm）、remember / recall（记忆目录）、ask_user（用户）。

    cardinal_spec(名字, 描述, 函数) 造一个 ToolSpec：schema 和 read_only 来自 cardinal.py，
    描述是给模型看的（决定它什么时候调用哪个工具），函数传本身、不加括号。

    每条描述都写清楚（P15）：返回什么、下一步该做什么、参数的格式和范围、什么时候该用、
    有什么代价。描述必须和代码一致：写了代码做不到的事，模型就会被误导。
    改任何一条描述，所有 live 测试和评测的缓存都会失效，要重新付费跑。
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
