"""P2 daily_digest：把一天的邮件写成一份晨报。

流程：并发给每封邮件分类（P1）→ 去掉 ignore、同一个 thread 只留一封 →
把剩下的拼成材料 → 调用一次模型写摘要。一天大约 250 封邮件，所以分类要并发。
"""
from concurrent.futures import ThreadPoolExecutor
from cs329z_hw1.pipelines.priority import classify_priority

# 排序用的紧急程度：数字越小越靠前。unknown（分类读不出来）和 normal 同级，不丢掉也不提前
Rank = {"urgent": 0, "normal": 1, "unknown": 1, "ignore": 2}

def label_emails(emails: list, lm) -> list:
    """给每封邮件分类，返回和 emails 一一对应的 [{"category", "reason"}, ...]。

    每封都要调用一次模型，一封一封等太慢；用 16 个线程同时调用。
    executor.map 返回的顺序和输入一致，所以第 i 个结果就是第 i 封邮件的。
    """
    with ThreadPoolExecutor(max_workers=16) as executor:
        results = list(executor.map(lambda email: classify_priority(email, lm), emails))
    return results

def filter_emails(emails: list, labels: list) -> list:
    """去掉 ignore 的邮件，同一个 thread_id 只留一封，返回 [(email, label), ...]。

    先按（紧急程度，日期）排序再去重：同一个 thread 里先遇到的就是最紧急的，
    紧急程度相同时是最早的那封，于是留下的正好是想要的那一封。
    """
    filtered_emails = []
    seen_thread_ids = set()
    for email, label in sorted(zip(emails, labels), key=lambda x: (Rank[x[1]["category"]], x[0].get("date", ""))):
        if label["category"] == "ignore":
            continue
        thread_id = email.get("thread_id")
        if thread_id not in seen_thread_ids:
            filtered_emails.append((email, label))
            seen_thread_ids.add(thread_id)
    return filtered_emails

def build_material(items: list) -> str:
    """把留下的邮件拼成给模型写摘要的材料。

    每封给发件人、分类、日期、主题和正文；正文只取前 500 个字符，
    250 封邮件的全文放不进一次调用。
    """
    material=""
    for item in items:
        material += f"Name: {item[0].get('from', 'N/A')}\n"
        material += f"Status: {item[1].get('category', 'N/A')}\n"
        material += f"Date: {item[0].get('date', 'N/A')}\n"
        material += f"Subject: {item[0].get('subject', 'N/A')}\n"
        material += f"Body: {item[0].get('body', 'N/A')[:500]}\n\n"
    return material

DIGEST_PROMPT = """
The task is to read a list of emails and summarize them into a digest.
The digest should be a concise summary of the emails, highlighting the most urgent and important information. The summary should be clear, informative, and easy to read.
The digest should include the following information for urgent email:
- Name of the sender
- Details of the email, including the name of the company or person, the specific address, and the specific request or issue mentioned in the email.
Each urgent email should be summarized in one sentence, focusing on the most important information.
Other emails should be summarized in a more general way, no more than three sentences totally, focusing on the titles.
The forbidden things in the digest are:
- Do not include any personal opinions or biases in the summary.
- Do not include any irrelevant information or details that are not directly related to the emails.
The digest should be written in a professional and neutral tone, avoiding any personal opinions or biases. The maximum length of the digest should be 250 words. If there are no emails to summarize, the digest should state that there are no emails to summarize.
"""

def digest_emails(emails: list, lm) -> str:
    """把一天的邮件写成晨报，返回摘要文字。"""
    # 1. 空的一天：直接返回一句话，不调用模型
    if not emails:
        return "No emails to digest."
    # 2. 分类，再去掉 ignore 和同一个 thread 的重复邮件
    labels = label_emails(emails, lm)
    items = filter_emails(emails, labels)
    # 3. 全被过滤掉了：也直接返回一句话，不为空材料调用模型
    if not items:
        return "No relevant emails to digest."
    # 4. 拼材料，调用一次模型写摘要
    material = build_material(items)
    messages = [{"role": "system", "content": DIGEST_PROMPT}, {"role": "user", "content": material}]
    reply = lm(messages)
    return reply
