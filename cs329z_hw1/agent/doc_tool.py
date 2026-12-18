"""P9 search_docs：公司文档的检索工具（建索引、搜索、按页阅读）。

渐进式披露：search 只给每条结果一小段 snippet（≤150 token），
模型决定要读哪份后，再用 read_doc 一页一页地读（每页 ≤800 token）。
"""

from cs329z_hw1.pipelines import bm25
from cs329z_hw1.tokens import CHARS_PER_TOKEN

CHUNK_LINES = 10           # 每块多少行：BM25 的索引单位是块，不是整篇文档
SNIPPET_MAX_TOKENS = 150   # search 结果里 snippet 的上限
WINDOW_MAX_TOKENS = 800    # read_doc 每页的上限：一次对话里工具结果加起来要压在 6000 token 以内


def run_build_docs_index(docs: list) -> dict:
    """把文档切块并建 BM25 索引。只建一次，search 和 read 共用。

    docs 是 data.load_docs() 的返回值：每个元素是 {"doc_id", "title", "text"}。
    返回的 index 里有三样东西：
      bm25_index  每块文字上的 BM25 索引（P3 的 build_index）
      chunk       块的列表，chunk[i] 就是 BM25 返回的第 i 号
      doc_by_id   doc_id → 整篇文档，read_doc 用它按 id 找原文
    """
    chunks = []
    for doc in docs:
        # 1. 每 CHUNK_LINES 行切一块，记下这块属于哪份文档、从第几行开始（行号从 1 数）
        for i in range(0, len(doc["text"].splitlines()), CHUNK_LINES):
            chunk_content = '\n'.join(doc["text"].split('\n')[i:i + CHUNK_LINES])
            chunks.append({"doc_id": doc["doc_id"], "title": doc["title"], "start_line": i + 1, "text": chunk_content})
    # 2. BM25 只要字符串列表，所以只把每块的文字交给它；块的编号 = 它在 chunks 里的位置
    bm25_index = bm25.build_index([chunk["text"] for chunk in chunks])
    # 3. doc_id → 整篇文档，read_doc 按名字直接取，不用一篇篇比
    doc_by_id = {doc["doc_id"]: doc for doc in docs}
    return {"bm25_index": bm25_index, "chunk": chunks, "doc_by_id": doc_by_id}


def run_search_docs(index: dict, query: str, k: int = 5) -> list[dict]:
    """搜索文档，返回最多 k 条 {"doc_id", "title", "snippet"}。

    查不到或 query 没有词时返回 []（bm25.search 本身就会返回空列表）。
    """
    final_results = []
    # 1. BM25 返回 [(块编号, 分数), ...]，已按分数从高到低排好
    results = bm25.search(index["bm25_index"], query, k)
    for result in results:
        # 2. 用块编号取出这一块；这块本身就包含查询词，直接拿来当 snippet
        chunk = index["chunk"][result[0]]
        # 3. count_tokens = 字符数 / CHARS_PER_TOKEN，所以截前 150*4 个字符就保证 ≤150 token
        snippet = chunk["text"][:SNIPPET_MAX_TOKENS * CHARS_PER_TOKEN]
        final_results.append({"doc_id": chunk["doc_id"], "title": chunk["title"], "snippet": snippet})
    return final_results


def run_read_doc(index: dict, doc_id: str, start_line: int = 1) -> dict:
    """从 start_line 开始读一页，返回 {"doc_id", "start_line", "end_line", "total_lines", "text"}。

    翻页由模型自己做：下次从 end_line + 1 开始调用；end_line == total_lines 表示读完了。
    doc_id 不存在抛 KeyError，start_line 越界抛 ValueError；registry 会把它们变成 tool_error。
    """
    # 1. 按 doc_id 取原文。用 [] 不用 .get：不存在时直接抛 KeyError（属于 LookupError）
    doc = index["doc_by_id"][doc_id]
    lines = doc["text"].splitlines()
    total_lines = len(lines)
    # 2. 行号只能在 1..total_lines 之间
    if start_line < 1 or start_line > total_lines:
        raise ValueError(f"start_line {start_line} is out of range for document with {total_lines} lines")
    # 3. 一行一行往这页里装；先算"加上这一行后"的长度，超过上限就停，保证这一页 ≤800 token
    window = []
    for line in lines[start_line - 1:]:
        if len('\n'.join(window) + '\n' + line) > WINDOW_MAX_TOKENS * CHARS_PER_TOKEN:
            break
        window.append(line)
    # 4. 从 start_line 开始装了 len(window) 行，最后一行就是 start_line + len(window) - 1
    end_line = start_line + len(window) - 1
    text = '\n'.join(window)
    return {"doc_id": doc_id, "start_line": start_line, "end_line": end_line, "total_lines": total_lines, "text": text}
