"""P12 memory：跨 session 的记忆，存在 memory_dir 下的 memory.txt 里，一行一条事实。

session 结束后 self.message 就没了，写进硬盘的文件还在：
同一个 memory_dir 的新 session 能读到，不同目录的 session 读不到。
"""
import os

class MemoryStore():
    """一个 session 的记忆存储。对象装着这个 session 的 memory_dir。

    store.remember / store.recall 是绑定方法，直接注册成工具：registry 只传模型给的
    fact 或 query，self（也就是目录）Python 会自动带上。和 P10 的闭包是同一个思路。
    """
    def __init__(self, memory_dir):
        self.memory_dir = memory_dir

    def remember(self, fact: str):
        """remember 工具：把一条事实追加到 memory.txt 末尾。"""
        # 测试给的 memory_dir 一开始可能还不存在，先建好
        if not os.path.exists(self.memory_dir):
            os.makedirs(self.memory_dir)
        memory_file = os.path.join(self.memory_dir, "memory.txt")
        # "a" 是追加模式：旧的事实不会被覆盖
        with open(memory_file, "a", encoding="utf-8") as f:
            f.write(fact + "\n")
        return None

    def recall(self, query: str) -> list[str]:
        """recall 工具：返回和 query 相关的事实，每条一行。"""
        memory_file = os.path.join(self.memory_dir, "memory.txt")
        # 还没存过任何东西：返回一句非空的提示（结果仍是 ok）
        if not os.path.exists(memory_file):
            return "I don't have any memories yet."
        with open(memory_file, "r", encoding="utf-8") as f:
            memories = f.readlines()
        # query 是一句自由文字，不会和存的事实一字不差，所以拆成单词、忽略大小写，
        # 只要有一个词出现在某条事实里，这条就算相关
        query_words = query.lower().split()
        return f"{'\n'.join(memory.strip() for memory in memories if any(word in memory.lower() for word in query_words))}"

    def read_all_facts(self) -> str:
        """不做筛选，返回全部事实，每条一行；没有就返回空字符串。

        不是工具，是 session 建立时由代码直接调用的：把全部记忆放进 system prompt，
        模型一开始就看得到，不用指望它自己想起来去 recall。
        """
        memory_file = os.path.join(self.memory_dir, "memory.txt")
        if not os.path.exists(memory_file):
            return ""
        with open(memory_file, "r", encoding="utf-8") as f:
            memories = f.readlines()
        return f"{'\n'.join(memory.strip() for memory in memories)}"
