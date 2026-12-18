"""P1 priority：用 LM 给一封邮件分类（urgent / normal / ignore），并给出理由。

模型的回复不一定守格式，所以解析分三层：先读 JSON，读不到就在全文里找标签词，
还找不到就老实返回 unknown，不去猜。
"""
import json
import re

LABELS = ("urgent", "normal", "ignore")  # 合法的三个标签；解析不出时用 "unknown"

SYSTEM_PROMPT = """This is a task to classify the priority of an email for its recipient.
Classify it as exactly one of: urgent, normal, ignore.

Judge every email from the point of view of the person it is addressed to
(the `to` field), at the time it was sent. The question is what that person
should do with the message, not how important the topic is to the company.

## urgent

The recipient has to act or decide soon. Two things must both be true:

1. The email asks the recipient to do something, or reports a live problem
   that the recipient is responsible for (an outage, a failed payment, a
   customer or manager escalating an issue).
2. There is time pressure: the email states or clearly implies that the
   action is needed the same day, the next working day, or by a stated
   deadline no more than two working days away.
   A working day is Monday to Friday, counted from the email's date.

Examples:

- "The bank rejected this morning's wire. I need you to approve the
  corrected one by 1:00 PM or we pay a late penalty."
- "The customer's CFO is threatening to cancel. Can you call him before
  4:00 today?"

## normal

Legitimate work or personal mail that was written for this recipient or for
a small working group, with no deadline in the next two working days. This
covers status updates and FYIs, ordinary questions, documents sent for
review without a near deadline, meeting scheduling for later dates, replies
in an ongoing discussion, and personal notes from friends or family.

Examples:

- "Attached is the draft term sheet. Let me know if you have comments
  before our meeting the week after next."
- "Thanks for lunch yesterday. Are you still coming to the lake in
  August?"

## ignore

Mail the recipient can leave unread at no cost: advertising and spam from
vendors, newsletters and news digests, announcements sent to large employee
lists (events, training offerings, facilities notices), and automated
notifications that do not require the recipient to do anything.

Examples:

- "This week only: 40% off all standing desks. Reply REMOVE to
  unsubscribe."
- "To all employees: the annual bake sale is in the lobby on Friday from
  11:00 to 1:00."

## Deciding between two labels

- The wording does not decide the label. An email with "URGENT" in the
  subject that asks nothing of the recipient is not `urgent`. A calm email
  that says "I need your signature by 3:00 PM today" is `urgent`.
- A request with a deadline more than two working days away, or with no
  deadline, is `normal`.
- Mass mailings and advertising are `ignore` even when they use words such
  as "act now" or "important", because nothing is asked of this recipient in
  particular.
- An automated notice that asks this specific recipient to act (for
  example, an expense report waiting for their approval) is `normal`, or
  `urgent` if it states a deadline within two working days.
- A short personal or social message from someone the recipient knows is
  `normal`, not `ignore`.
Please provide your answer in the following JSON format:
{
    "category": "<one of the labels>",
    "reason": "<your reasoning for the classification>"
}
Make sure to only return valid JSON, and nothing else.
"""


def format_email(email: dict) -> str:
    """把一封邮件拼成给模型看的文本：发件人、收件人、日期、主题、正文。

    分类要站在收件人的角度、按发信那天判断，所以 to 和 date 都要给模型看；
    to 是一个列表，用逗号连起来。
    """
    text=""
    text+=f"From: {email['from']}\n"
    text+=f"To:{', '.join(email['to'])}\n"
    text+=f"Date: {email['date']}\n"
    text+=f"Subject: {email['subject']}\n"
    text+=f"{email['body']}\n"
    return text

def make_reason(reply:str,data=None)->str:
    """决定返回给用户的理由，保证不是空字符串。

    优先用 JSON 里的 reason；没有就用模型的原话；原话也是空的，就说明模型回了空。
    """
    if data is not None:
        reason = data.get("reason")
        if isinstance(reason, str) and reason.strip():
            return reason.strip()
    if reply.strip():
        return reply.strip()
    return "model returned an empty reply"

def parse_reply(reply: str) -> dict:
    """从模型回复里读出 {"category", "reason"}，category 读不出来就是 "unknown"。"""
    # 1. 正路：找第一个 { 到最后一个 }，当 JSON 读 category。
    #    模型常在 JSON 前后加几句话，所以不能直接 json.loads 整段回复
    start = reply.find("{")
    end = reply.rfind("}")
    if start != -1 and end != -1:
        try:
            data = json.loads(reply[start : end + 1])
            category = str(data.get("category", "")).lower()
            if category in LABELS:
                reason=make_reason(reply,data)
                return {"category": category, "reason": reason}
        except Exception:
            pass  # 不是合法 JSON：交给下面的兜底
    # 2. 兜底 1：没按格式写，但答案可能还在文字里。
    #    只出现一种标签词才采用；出现两种以上说明模型在比较，不能确定是哪个
    found = re.findall(r"\b(urgent|normal|ignore)\b", reply.lower())
    if len(set(found)) == 1:
        reason=make_reason(reply,None)
        return {"category": found[0], "reason": reason}
    # 3. 兜底 2：真的读不出来，返回 unknown，不瞎猜
    reason=make_reason(reply,None)
    return {"category": "unknown", "reason": reason}




def classify_priority(email: dict, lm) -> dict:
    """给一封邮件分类：调用一次模型，返回 {"category", "reason"}。"""
    # system 放分类规则（每封都一样），user 放这一封邮件
    messages=[]
    messages.append({"role": "system", "content": SYSTEM_PROMPT})
    messages.append({"role": "user", "content": format_email(email)})
    reply=lm(messages)
    return parse_reply(reply)
