from cs329z_hw1.pipelines import bm25 
from cs329z_hw1.tokens import CHARS_PER_TOKEN
def run_build_docs_index(docs: list) -> dict:
    """
    建立一个索引，方便后续搜索和阅读文档。docs 是一个列表，每个元素是一个 dict，包含 doc_id, title, content。
    返回一个字典，包含 bm25_index 和 doc_by_id。
    bm25_index 是一个字典，包含 postings, doc_len, N, avgdl
    doc_by_id 是一个字典，键是 doc_id，值是 doc 本身。
    """
    chunks=[]
    for doc in docs:
        # 每N行切成一个chunk，N取10，造成一个列表，列表里每个元素是一个dict，包含doc_id, title, content，加入到chunks里 
        for i in range(0, len(doc["text"].splitlines()), 10):
            chunk_content = '\n'.join(doc["text"].split('\n')[i:i+10])
            chunks.append({"doc_id": doc["doc_id"], "title": doc["title"], "start_line": i+1, "text": chunk_content})
    bm25_index=bm25.build_index([chunk["text"] for chunk in chunks])
    # 生成一个字典，键是doc_id，值是doc本身，方便后续查找
    doc_by_id={doc["doc_id"]: doc for doc in docs}
    return {"bm25_index": bm25_index, "chunk": chunks, "doc_by_id": doc_by_id}


    


def run_search_docs(index: dict, query: str, k: int = 5) -> list[dict]:
    """
    搜索文档索引，返回前 k 个结果。
    """
    # 用 bm25.search 查找，返回一个列表，列表里每个元素是一个dict，包含doc_id, title, snippet
    final_results=[]
    results=bm25.search(index["bm25_index"], query, k)
    for result in results:
        chunk=index["chunk"][result[0]]
        #截取小于150tokens的内容
        snippet=chunk["text"][:150*CHARS_PER_TOKEN]
        final_results.append({"doc_id": chunk["doc_id"], "title": chunk["title"], "snippet": snippet})
    return final_results

def run_read_doc(index: dict, doc_id: str, start_line: int = 1) -> dict:
    """
    读取文档索引，返回一个字典，包含 doc_id, start_line, end_line, total_lines, text。
    """
    # 用 doc_by_id 查找，返回一个字符串，包含从 start_line 开始的内容
    doc=index["doc_by_id"][doc_id]
    lines=doc["text"].splitlines()
    total_lines=len(lines)
    if start_line < 1 or start_line > total_lines:
        raise ValueError(f"start_line {start_line} is out of range for document with {total_lines} lines")
    #从startline开始，截取小于1500tokens的内容，返回一个字典，包含doc_id, start_line, end_line, total_lines, text
    window=[]
    for line in lines[start_line-1:]:
        if len('\n'.join(window)+'\n'+line) > 1500*CHARS_PER_TOKEN:
            break
        window.append(line)
    end_line = start_line + len(window) - 1
    text = '\n'.join(window)    
    return {"doc_id": doc_id, "start_line": start_line, "end_line": end_line, "total_lines": total_lines, "text": text}