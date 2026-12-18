"""P3 BM25：自己实现的 BM25 检索，Part 1 的邮件检索和 Part 2 的文档、邮件工具都用它。

索引是倒排表：每个词 → 出现它的文档和次数。搜索时只看查询里的词出现过的文档，
不用把所有文档从头扫一遍。
"""
from collections import Counter
from cs329z_hw1.tokenizer import tokenize
import math


def build_index(docs: list[str]) -> dict:
    """给一组文本建 BM25 索引，返回一个 dict。

    文档用它在 docs 里的位置（0, 1, 2, ...）当编号，search 返回的也是这个位置。
    """
    postings = {}   # 词 → [(文档位置, 这个词在这篇里出现的次数), ...]
    doc_len = []    # 每篇文档的词数，算长度归一化要用
    for doc_id, text in enumerate(docs):
        # 1. 分词，记下这篇的长度。没有词的文档长度是 0，但仍然算一篇（计入 N 和平均长度）
        tokens = tokenize(text)
        doc_len.append(len(tokens))
        # 2. 数出这篇里每个词出现几次，追加到这个词的倒排表末尾
        counter = Counter(tokens)
        for term, count in counter.items():
            if term not in postings:
                postings[term] = []
            postings[term].append((doc_id, count))

    # 3. 文档总数 N 和平均长度 avgdl：idf 和长度归一化要用，建索引时算好，搜索时直接拿
    N = len(docs)
    avgdl = sum(doc_len) / N if N > 0 else 0
    return {"postings": postings, "doc_len": doc_len, "N": N, "avgdl": avgdl}

def search(index: dict, query: str, k: int, k1=1.5, b=0.75) -> list:
    """返回最多 k 个 (文档位置, 分数)，分数从高到低；查不到返回 []。"""
    postings = index["postings"]
    doc_len = index["doc_len"]
    N = index["N"]
    avgdl = index["avgdl"]
    scores = {}
    # 1. 查询和文档用同一个分词器；重复的词只算一次
    query_tokens = tokenize(query)
    query_tokens = set(query_tokens)
    # 2. 每个查询词给出现它的文档加分，一篇文档的总分是各个词的分数之和
    for term in query_tokens:
        if term not in postings:
            continue  # 没有任何文档含这个词，对排名没有影响
        # idf：含这个词的文档越少（df 越小），这个词越能区分文档，分数越高
        df = len(postings[term])
        idf = math.log((N - df + 0.5) / (df + 0.5) + 1)
        # tf 部分：出现次数越多分越高，但会饱和（k1 控制）；长文档按长度打折（b 控制）
        for doc_id, tf in postings[term]:
            score = idf * (tf * (k1 + 1)) / (tf + k1 * (1 - b + b * doc_len[doc_id] / avgdl))
            if doc_id not in scores:
                scores[doc_id] = 0
            scores[doc_id] += score
    # 3. 按分数从高到低排；分数相同时位置小的在前，保证结果固定
    ranked_docs = sorted(scores.items(), key=lambda x: (-x[1], x[0]))
    return [(doc_id, score) for doc_id, score in ranked_docs[:k]]
