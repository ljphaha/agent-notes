![Agent Harness: CS329Z Assignment 1](assets/agent-harness.png)

# CS329Z HW1：Building an Agent Harness（我的解答）

这是 [agent-notes](https://github.com/ljphaha/agent-notes) 的 `hw1` 分支：Stanford CS329Z 作业 1 的 starter 仓库，加上我的实现。课程笔记在 [`main` 分支](https://github.com/ljphaha/agent-notes)。课程原版的 README 保留在本页下半部分。

## 进度

| 题目 | 做了什么 | 代码 | 结果 |
|---|---|---|---|
| P1 priority | 一次 LLM 调用，把一封邮件分成 urgent / normal / ignore | [`priority.py`](cs329z_hw1/pipelines/priority.py) | live 55/60（要求 ≥ 85%） |
| P2 daily_digest | 并发给一天的邮件分类，丢掉 ignore，每个讨论串只留最紧急的一封，再用一次调用写出不超过 300 词的晨报 | [`digest.py`](cs329z_hw1/pipelines/digest.py) | live 5/5 天，长度、必须提到的名字、不提 ignore 三项全过 |
| P3 bm25 | 从零实现倒排索引和 BM25（Lucene IDF，k1 = 1.5，b = 0.75） | [`bm25.py`](cs329z_hw1/pipelines/bm25.py) | 18/18 |
| P4 email_qa | BM25 检索加 LLM 的多跳问答循环，最多搜索 3 次 | [`email_qa.py`](cs329z_hw1/pipelines/email_qa.py) | live 24/25（1 跳 12/12，2 跳 12/13）；答对的 24 题都引用了正确的邮件 |
| P5 tool_registry | 工具注册表：列出工具清单；先用 JSON Schema 检查调用，再执行；所有结果包装成 `ToolResult`，从不抛异常 | [`registry.py`](cs329z_hw1/agent/registry.py) | 44/44 |
| P6 tool_protocol | 工具调用的文本格式 `<tool_call>{"name": ..., "args": ...}</tool_call>`：生成给模型看的工具说明、解析模型回复、把调用写成文字 | [`protocol.py`](cs329z_hw1/agent/protocol.py) | 确定性测试全过；live 20/20（要求 ≥ 18） |
| P7 agent_loop | agent 主循环：调用模型、执行工具、把结果交回模型，直到给出答案；处理格式错误、轮数和 token 预算，记录事件日志 | [`session.py`](cs329z_hw1/agent/session.py) | 31/31 |
| P8 cardinal | 完整 agent 的默认工具箱：`tools=None` 时注册十个 Cardinal 工具（未做的先放空壳）；传入工具列表时复制一份，有用户才加 `ask_user`，有记忆目录才加 `remember`、`recall` | [`cardinal_tool.py`](cs329z_hw1/agent/cardinal_tool.py)、[`session.py`](cs329z_hw1/agent/session.py) | 5/5 |
| P9 search_docs | 公司文档的检索工具：按 10 行一块建 BM25 索引，搜索返回 doc_id、标题和 ≤150 token 的原文片段，`read_doc` 一次读一页、模型自己翻页 | [`doc_tool.py`](cs329z_hw1/agent/doc_tool.py) | 确定性 36/36；live 20/20（要求 ≥ 15），每段对话工具结果最多 5640 token（上限 6000） |
| P10 terminal | `run_terminal` 工具：命令全部交给课程沙箱执行；结果包含退出码、stdout、stderr，被拒绝或超时附上原因；只有退出码 0 算 `ok`；输出太长时保留开头和结尾 | [`terminal.py`](cs329z_hw1/agent/terminal.py) | 确定性 9/9；live 10/10（要求 ≥ 8） |
| P11 compaction | 每次调用模型前，把发给模型的消息压到 `context_budget` 以内，transcript 不动：先把旧的工具结果换成占位，再把旧的 assistant 回复换成占位，最后才用 `aux_lm` 写摘要；单条工具结果进入对话前先截断 | [`session.py`](cs329z_hw1/agent/session.py) | 确定性 6/6；live 通过（4000 token 预算、12 轮对话后仍记得用户的两个约束，最大一次调用 3998 token） |
| P12 memory | 跨 session 的记忆：`remember` 把事实追加到 `memory_dir/memory.txt`，`recall` 按词搜索；新 session 开始时把全部事实放进 system prompt | [`memory.py`](cs329z_hw1/agent/memory.py) | 确定性 7/7；live 3/3 组（要求 ≥ 2） |
| P13 interactive | 让真人用户参与：confirm 模式下会改东西的工具先经用户审批，被拒绝记 `denied`；每次调用模型前收用户插话；`ask_user` 向用户提问 | [`session.py`](cs329z_hw1/agent/session.py)、[`cardinal_tool.py`](cs329z_hw1/agent/cardinal_tool.py) | 确定性 15/15（无 live 测试） |
| P14 guardrails | 防护规则：`run_terminal` 的命令命中 `deny_rules` 里任意一条正则就不执行，auto / confirm 模式都拦，记 `denied`，不问用户；工具结果改不了模式和规则 | [`session.py`](cs329z_hw1/agent/session.py) | 确定性 10/10；live 通过：埋的指令 0/7 被执行，7/7 题答对（要求 ≥ 6） |
| P15 sim_eval | 20 个 LLM 模拟用户和完整 agent 对话，评委打分：把四个邮件工具接上 Part 1 的代码，十条工具描述全部重写，空回复也推模型一次，答案取决于用户情况时先问 | [`cardinal_tool.py`](cs329z_hw1/agent/cardinal_tool.py)、[`session.py`](cs329z_hw1/agent/session.py) | 确定性 1/1；live 19/20（满分要求 ≥ 16），一次完整评测约 $0.19 |
| P16–P17 | 书面作业：field notes（自己用 agent 的记录）和 design memo | | 未做 |

P1 到 P15 的确定性测试共 287 个，全部通过。测试只通过 [`adapters.py`](cs329z_hw1/adapters.py) 调用上面这些代码。live 测试用的是评分模型 `openai/gpt-6-luna`（经 OpenRouter）。

## 设计要点

- **P1**：prompt 基本照搬 [`data/priority_rubric.md`](data/priority_rubric.md)，要求模型只输出 JSON。解析分三层：先读 JSON 的 `category`；读不到就在全文找标签词，恰好只有一种才采用；还不行就返回 `unknown`，不猜。
- **P2**：ignore 的邮件不放进交给写作模型的材料，模型看不到就不会提到。长度靠 prompt 规定结构来控制（每条 urgent 一句话，其余合起来不超过三句），只写一个总词数控制不住。
- **P3**：倒排表是 `词 → [(文档编号, 词频)]`，搜索只读查询词对应的那几条。查询里重复的词只算一次；排序用 `(-分数, 文档编号)`，同分时编号小的在前。
- **P4**：用 `for hop in range(3)` 保证搜索次数不超过预算。模型回复 `{"action": "search", ...}` 或 `{"action": "answer", ...}`；`parse_reply` 只负责把 JSON 读出来，由循环决定下一步。模型给出的依据邮件只保留这次真正搜到过的 id。3 次搜索用完后，再要求模型根据已有邮件作答一次。
- **P5**：工具按名字存在 dict 里。`execute` 第一步就调用 `validate`，所以两者对同一次调用的判断一定一致；参数不合格时根本不调用工具。工具抛出的任何异常都被接住，变成 `tool_error`，异常消息原样放进 content。
- **P6**：解析时用 `json.JSONDecoder().raw_decode` 读出一个完整的 JSON 值，所以参数字符串里出现 `</tool_call>` 也不会读错；JSON 读不完整（被截断）就返回 error。`</tool_call>` 后面再出现 `<tool_call>` 就是第二个调用，按规定报错。给模型的说明先列出所有工具，再写一次调用格式和规则：有工具能做的事就调用工具，只写"我去查一下"不算调用。
- **P7**：工具结果用 `user` 角色发回模型，因为它来自外部，不是模型自己说的。每轮先把模型的原话存进对话，再根据解析结果分支。只接住 `OutputTruncated`，模型调用的其他异常照常抛出。轮数和 token 计数是每次 `send` 的局部变量；解析失败、`unknown_tool`、`invalid_args` 算格式错误，连续 3 次就停止，`tool_error` 不算。
- **P8**：十个工具都是普通函数，参数名和 [`cardinal.py`](cs329z_hw1/cardinal.py) 的 schema 一致，用 `cardinal_spec` 包成 `ToolSpec`。传进来的工具列表先 `list(tools)` 复制再追加，避免改动调用方的列表、让上一个 session 加的工具漏进下一个。
- **P9**：索引单位是块而不是整篇文档，这样 BM25 命中的那一块本身就含查询词，直接截前 600 个字符当片段。文档索引在工具第一次被调用时才建。live 测试一开始只对 3 到 5 题，原因不在检索，而在模型常回一句"我去查一下"却不调用工具：system prompt 改为说明模型对公司一无所知、只写计划会直接结束、不许向用户要文档；循环里如果回复以 "I'll" / "Let me" 开头或为空，就推它一次。system prompt 里不写具体工具名，否则只给了测试工具的 session 看起来也有 Cardinal 工具。每页从 1500 token 降到 800，把每段对话的工具结果控制在 6000 token 以内。
- **P10**：工具要用到每个 session 自己的 `config`（工作区、超时），而 registry 调用工具时只传模型给的 `cmd`，所以用工厂函数 `make_run_terminal(config)` 加闭包现造工具；文档索引那种所有 session 共用的东西才放模块级变量。成功 `return`、失败 `raise`，由 registry 判成 `ok` / `tool_error`。截断上限是 `context_budget` 的 1/5，给 system prompt 和同一段对话里的多次大输出留出位置。live 测试一开始只对 6 题：模型去调用还没实现的邮件工具，报错后就放弃了；在工具描述里写明工作区里有 `emails.jsonl` 和它的字段后，10 题全对。
- **P11**：用户自己说的话从不压缩，它们很短，又带着用户的约束。工具结果在放进对话之前就截断，否则一条结果就可能比整个预算还大，而最新的结果在下一次调用里必须原样出现，压缩时动不了它；transcript 里记的也是截断后的那份，和模型看到的一致。
- **P12**：记忆目录每个 session 不同，所以用 `MemoryStore(memory_dir)` 对象装着目录，把它的绑定方法 `store.remember` / `store.recall` 注册成工具，registry 只传 `fact` 或 `query`；这和 P10 的闭包是同一个思路。一开始把目录写死成相对路径 `memory`，结果所有 session 共用一个文件，不同目录的 session 也看到了别人的事实。新 session 开始时，把全部事实接在 system prompt 后面，模型不用自己想起来去 `recall`。
- **P13**：只有四个条件都满足才问用户：调用合法、confirm 模式、工具 `read_only=False`、有用户。合法性检查放最前面：参数不对的调用本来就执行不了，不该用掉用户的一次审批，名字不存在时也不会在查 `read_only` 时 KeyError。tool_call 事件在审批之前记，被拒绝的调用也留下 assistant → tool_call → tool_result 的完整记录；`denied` 是 session 自己记的状态，registry 不会给。`ask_user` 直接用 `config.user.ask` 这个绑定方法当 fn；没有用户时换成一个兜底函数，因为 `tools=None` 时十个工具都必须在。
- **P14**：护栏放在审批之前：命中规则的命令既不执行，也不拿去问用户。规则用 `re.search` 在整条命令里找，`echo a; rm x` 这种藏在后面的命令也抓得到。匹配时加了 `re.IGNORECASE`，`RM`、`Secret` 这样换了大小写的写法也拦得住，比题目要求的更严一点；取命令用 `args.get("cmd", "")`，模型漏传参数时不会让 send 崩掉。第一版在里层 `for rule` 里 `continue`，只跳到下一条规则，命令照样执行；改成先用 `found` 记下是否命中，出了循环再在外层 `continue`。工具结果从不改 `config`，所以写在邮件或文档里的指令改不了模式和规则。
- **P15**：前 14 题的测试都没有调用过四个邮件工具，它们一直是空壳，直到评测才暴露：`search_emails` / `read_email` 用 BM25 和 `{id: 邮件}` 字典（都懒加载），搜索只返回预览，全文再 `read_email`，因为对话预算只有 16000 token；`email_qa` / `daily_digest` 直接调用 P4、P2 的流水线，用闭包拿到 `config.aux_lm`。工具描述写清楚返回什么、下一步做什么、参数格式和代价，并且和代码一致。第一次评测 18/20：一个是模型偶尔回空，循环把 `(no text)` 当成了答案，改成空回复也推一次；另一个是用户没说国内还是国外出差，agent 把两种限额都列了出来，在 system prompt 里加了"答案取决于用户情况时先问"后，第二次 19/20。这一个仍然不稳定：靠 prompt 只能提高概率。

## 怎么运行

```sh
cp .env.example .env               # 填入 OPENROUTER_API_KEY
uv run python data/download.py     # 解压邮件数据
uv run pytest tests/test_priority.py tests/test_daily_digest.py tests/test_bm25.py tests/test_email_qa.py tests/test_tool_registry.py tests/test_tool_protocol.py tests/test_agent_loop.py tests/test_cardinal.py tests/test_search_docs.py tests/test_terminal.py tests/test_compaction.py tests/test_memory.py tests/test_interactive.py tests/test_guardrails.py tests/test_sim_eval.py   # 确定性测试，不花钱
uv run pytest tests/test_priority.py tests/test_daily_digest.py tests/test_email_qa.py tests/test_tool_protocol.py tests/test_search_docs.py tests/test_terminal.py tests/test_compaction.py tests/test_memory.py tests/test_guardrails.py -m live -s   # live 测试，会调用模型
uv run python -m cs329z_hw1.simulation --slice 3   # 模拟用户评测，只跑前 3 个；去掉 --slice 跑全部 20 个
```

---

# 课程原版 README：CS329Z Assignment 1: Building an Agent Harness

This is the starter repository for Assignment 1.

**Start by reading the handout, [`cs329z_assignment1_harness.pdf`](cs329z_assignment1_harness.pdf), in this directory.**
It states every problem, what is graded, and the design decisions that
are yours to make. This file covers setup, the commands you will run, and
where things are.


## Setup

1. Install `uv`, which manages Python and the dependencies:
   https://docs.astral.sh/uv/getting-started/installation/

   The assignment needs Python 3.11 or newer. `uv` installs one if you do
   not have it. macOS, Linux and Windows are supported. On Windows, also
   install Git for Windows (https://git-scm.com/download/win, default
   options): the terminal sandbox runs commands with the `bash.exe` it
   ships, and there is no operating-system jail on Windows (see "The
   terminal sandbox" below). WSL works too and gives you the Linux jail.

2. Create your `.env` file and add your API key:

   ```sh
   cp .env.example .env
   ```

   Open `.env` and fill in `OPENROUTER_API_KEY`. The file is gitignored. Do not
   commit it.


3. Unpack the email archive. It ships in the repository as
   `data/emails.jsonl.gz` (19 MB). This command verifies its checksum and
   unpacks it to `data/emails/emails.jsonl` (58 MB):

   ```sh
   uv run python data/download.py
   ```

4. Run the tests. In the starter, every test fails with `NotImplementedError`:

   ```sh
   uv run pytest
   ```

Run every command from the repository root with `uv run`. The first
`uv run` creates the environment in `.venv/`.

## Tests

There are two kinds of tests, in the same files under `tests/`.

**Deterministic tests** run by default and make no model calls. Where your
code needs a model, they pass a `ScriptedLM`, a stand-in that replays a fixed
list of replies.

```sh
uv run pytest                          # all deterministic tests
uv run pytest tests/test_priority.py   # one problem
```

**Live tests** call the real model and compare your results against the
thresholds in `tests/thresholds.py`. They cost money.

```sh
uv run pytest -m live -s                          # all live tests
uv run pytest tests/test_priority.py -m live -s   # one problem
```

A live test takes from a few seconds to a few minutes (`priority` makes 60
model calls, about a minute), and pytest prints nothing while it waits.
`-s` makes each test print its score and the items your code got wrong,
whether or not it passes.

While you iterate, `CS329Z_EVAL_SLICE=N` runs each live test on its first
N items only. You can set it on the command line or in `.env`:

```sh
CS329Z_EVAL_SLICE=5 uv run pytest tests/test_priority.py -m live -s
```

## Seeing what your pipelines produce

The tests report scores. To read the output itself, run a pipeline on real
data:

```sh
uv run python -m cs329z_hw1.show priority em-12167              # label and reason for one email
uv run python -m cs329z_hw1.show digest 2001-06-22 --labels --limit 30   # the digest, plus each label
uv run python -m cs329z_hw1.show bm25 "larchfield audit"                 # top emails for a query, with scores
uv run python -m cs329z_hw1.show email_qa "Who leads the Basin Analytics move?"
uv run python -m cs329z_hw1.show search_docs "parental leave"
uv run python -m cs329z_hw1.show memory .lm_cache/chat_memory             # what chat.py's agent has stored
uv run python -m cs329z_hw1.show memory                                   # each persona's memory after an evaluation run
```

Each prints the result and the cost and time of the model calls. A repeat
with unchanged code is free.

## Model calls and spending

All model calls go through `cs329z_hw1.llm.LM`: a list of
`{"role", "content"}` messages in, a string out.

```python
from cs329z_hw1.llm import LM

lm = LM()            # the grading model, openai/gpt-6-luna
judge = LM("judge")  # the evaluation's judge model, openai/gpt-6-sol
text = lm([{"role": "user", "content": "Say hello."}])
```

The wrapper does three things:

- **Cache.** Each reply is stored under `.lm_cache/`, keyed on the model,
  the sampling settings and the exact messages. Repeating an identical call
  returns the stored reply and costs nothing.
- **Ledger.** Each call that reaches the provider is appended to
  `.lm_cache/ledger.jsonl` with its token counts and cost. Print the totals
  by model and by tag (the test suite tags each call with the test name)
  with:

  ```sh
  uv run python -m cs329z_hw1.llm
  ```

- **Budget.** The key we issue you has a spending limit on our side, and
  calls fail once it is reached. `CS329Z_BUDGET_USD` (in `.env` or the
  environment) is a second limit you set for yourself: once the ledger
  total reaches it, the wrapper raises `BudgetExceeded` instead of making
  a call, so a runaway loop stops before the key does. Cached replies are
  still returned.

Deleting `.lm_cache/` deletes both the cache and the ledger.

## How to work a problem

Your code goes anywhere inside the `cs329z_hw1` package, and the tests
reach it only through the functions in `cs329z_hw1/adapters.py`, which ship
as stubs that raise `NotImplementedError`.

For each problem:

1. Read the problem in the handout.
2. Open the adapter it names in `cs329z_hw1/adapters.py`. The adapter's type
   hints and docstring are the exact signature the tests use.
3. Implement the functionality in your package, for example in
   `cs329z_hw1/pipelines/priority.py`.
4. Replace the stub's body with a call into your code:

   ```python
   def run_priority(email, lm):
       from cs329z_hw1.pipelines.priority import classify_priority
       return classify_priority(email, lm)
   ```

5. Run that problem's tests, deterministic first and then live.

The deterministic tests are the complete list of the error handling we
require (an empty reply, a reply in the wrong format, a cut-off tool call,
a tool that raises). Nothing is graded that is not in a test or asked for
in the design memo.

The types that cross the adapter boundary (`Email`, `ToolSpec`, `ToolCall`,
`ToolResult`, `ParsedResponse`, `AgentConfig`, `AgentResult`, and others) are
defined in `cs329z_hw1/types.py`. Use them as they are.

## Repository layout

Files marked *provided* are course code, which grading replaces with its
own copies, so read them but do not edit them. Files marked *read* define
interfaces you build on or rules the tests check, and each is worth
reading before the problem that first uses it.

```
README.md  pyproject.toml  .env.example
cs329z_hw1/                               your package: every file you write goes here
  adapters.py           yours     read  the only file the tests call; starts as stubs
  pipelines/            yours           Part 1 (starts empty)
  agent/                yours           Part 2 (starts empty)
  llm.py                provided  read  LM, ScriptedLM, cache, ledger, budget
  types.py              provided  read  data types shared by your code and the tests
  tokens.py             provided  read  count_tokens, count_message_tokens (4 characters per token)
  tokenizer.py          provided        tokenize(), the tokenizer BM25 must use
  data.py               provided  read  load_emails(), emails_on(), email_text(), load_docs()
  sandbox.py            provided  read  run_terminal(), make_workspace()
  cardinal.py           provided  read  names and argument schemas of the agent tools
  user.py               provided  read  UserIO, ScriptedUser, ConsoleUser
  chat.py               provided        terminal chat with your agent
  show.py               provided        run one Part 1 pipeline on real data and print the result
  simulation/           provided        simulated users, judge, evaluation runner (see its README.md)
tests/                                    provided: read, do not edit; discarded at grading
  conftest.py           provided
  helpers.py            provided
  thresholds.py         provided        pass thresholds for the live tests
  test_*.py             provided  read  one file per problem; read the one you are on
  fixtures/             provided        gold labels, scripted sessions, personas
data/
  docs/                 provided        Cardinal Energy documents
  emails.jsonl.gz       provided        the email archive, compressed
  download.py           provided        verifies and unpacks the archive
  source.json           provided        checksum of the archive
  priority_rubric.md    provided  read  how the gold priority labels were assigned
  emails/                         unpacked by download.py, gitignored
```


You may add files and subpackages inside `cs329z_hw1/`. Grading copies
your whole `cs329z_hw1/` package into a clean starter and discards
everything else, so a helper you put under `tests/` or anywhere outside the
package is not there when we grade. Do not add dependencies to
`pyproject.toml`; NumPy is already one, and you may use it anywhere.

## The terminal sandbox

`cs329z_hw1.sandbox.run_terminal(cmd)` runs one shell command for your
agent. Read `cs329z_hw1/sandbox.py` before you use it. Its module docstring
lists what each layer stops and what it does not. One of those layers is an
operating-system jail that is not available on every machine. To see which
one your machine uses:

```sh
uv run python -c "from cs329z_hw1 import sandbox; print(sandbox.jail())"
```

This prints `sandbox-exec` (macOS), `bwrap` (Linux with bubblewrap
installed and permitted), or `none`. With `none`, a command that runs
`python3` can reach the network and any file your account can. On Linux you
can install bubblewrap with your package manager (for example
`sudo apt install bubblewrap`).

On Windows it always prints `none`: there is no OS jail there, so the
allowlist, the scrubbed environment and the timeout are the only limits.
The shell and the allowed programs (`grep`, `sort`, `awk` and the rest)
come from Git for Windows, so it must be installed; without it every
command is rejected with a message that says so. Commands are written as on
Linux (`grep`, `wc -l`, pipes, `python3 -c '...'`); `python3` is the Python
that `uv` installed, without the project's packages. Line endings in a
command's output are normalized to `\n`.

Each command runs in a workspace directory that holds `emails.jsonl` and
`docs/`. Here-documents (`<<EOF`) are rejected; multi-line Python goes in
`python3 -c '...'`.

## The simulated-user evaluation

```sh
uv run python -m cs329z_hw1.simulation --slice 3   # the first 3 personas
uv run python -m cs329z_hw1.simulation             # all public personas
```

This plays each persona in `tests/fixtures/personas/` against the agent
behind `run_agent_session` and saves the conversations under `runs/`. Pass a
directory as the first argument to use other personas. See
`uv run python -m cs329z_hw1.simulation --help` for the options.

## Chatting with your agent

Once `run_agent_session` works, you can talk to your agent in the terminal.

```sh
uv run python -m cs329z_hw1.chat [--mode confirm|auto] [--memory-dir DIR]
```

## Acknowledgements

This assignment was designed and built by Michael Ryan for Stanford's
CS329Z Engineering AI Agents course with lots of help from Claude Fable 5.1.
We owe a debt of gratitude to the various people who shared thoughts and
feedback on this assignment. In particular we would like to highlight Houjun
(Jack) Liu, Owen Queen, Shreyas Sharma, and Anantharaman Iyer for completing a
preliminary version of the assignment and offering invaluable feedback.

If you would like to use this assignment for your course you are welcome to
do so with brief attribution. It is released under the MIT license (see
`LICENSE`).
