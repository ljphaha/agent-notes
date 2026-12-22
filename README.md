# AI Agent 课程笔记

自学 AI Agent 工程的课程笔记，用 LaTeX（ElegantBook 模板）编写。

课程从一次 LLM 调用开始，逐步搭出能检索、调用工具、管理上下文、接受用户审批的 Agent，再学习用运行轨迹和验证器判断它是否真正完成了任务。

## 学习材料

- **主教材**：李博杰《深入理解 AI Agent：设计原理与工程实践》（[在线版](https://bojieli.github.io/ai-agent-book/) · [配套代码](https://github.com/bojieli/ai-agent-book)）
- **辅助材料**：Stanford CS329Z *Engineering AI Agents*（Fall 2026）的课件与阅读清单（[课程主页](https://cs329z.stanford.edu/)）
- **作业**：CS329Z 原版 [HW1 Building an Agentic Harness](https://github.com/cs329z/assignment1-harness)、[HW2 Building an Evaluation Task](https://github.com/cs329z/assignment2-harness)
- 论文按单元选读，作为补充

## 笔记目录

| 讲 | 主题 | PDF |
|---|---|---|
| 1 | Agent、工作流与 Harness：谁决定下一步、工具调用怎么发生、Harness 五要素、上下文的组成与 ReAct 轨迹 | [ai-agent-note-1.pdf](ai-agent-note-1.pdf) |
| 2 | 固定流水线、BM25 与多跳检索：把一次调用写成规格说明、防御式解析、多次调用的分工、RAG 与 BM25、倒排索引与检索评价、多跳检索 | [ai-agent-note-2.pdf](ai-agent-note-2.pdf) |
| 3 | 工具协议与 Agent 循环：工具与 MCP、工具注册表与结果状态、工具设计原则与参数保真、Chat Template 与文本调用协议、Agent 循环的终止与预算、错误回传、工具分类与工具太多时的按需加载 | [ai-agent-note-3.pdf](ai-agent-note-3.pdf) |
| 4 | 文档工具、终端与上下文管理：检索工具与渐进式披露、Agent Skills、执行工具的安全设计与长输出观察策略、Transformer 三性质与 KV Cache、Prompt Cache 与缓存友好的上下文、上下文压缩、子 Agent 隔离与状态栏 | [ai-agent-note-4.pdf](ai-agent-note-4.pdf) |
| 5 | 跨会话记忆、用户审批与防注入：记忆的类型与层次、记什么何时记存在哪、记忆评估、四种存储格式、记忆的更新与整理、人在回路与审批模式、插话与反问、提示注入、三层护栏、致命三要素与语义解析、提议者—审核者 | [ai-agent-note-5.pdf](ai-agent-note-5.pdf) |
| 6 | 用模拟用户评测完整 Agent：评估任务的组成（任务设定与评估协议）、Pass@k 与 Pass^k、模拟用户（分步透露与事实锚定、双控环境）、程序检查与 LLM-as-a-Judge、评判偏差与古德哈特定律、Rubric 四原则、可信分数的四条标准、失败归因（首个错误、直接错误/症状/原因、最终状态与最终答复分开验收、因果链）、端到端回归与轨迹前缀回归 | [ai-agent-note-6.pdf](ai-agent-note-6.pdf) |
| 7 | 运行公开 Benchmark 并读懂轨迹：评测基本术语（task、trial、trajectory、两种 harness）、Harbor 任务格式、评估环境五要素、Agent 环境与验证环境隔离、三代代码评测（HumanEval → SWE-bench Verified → Terminal-Bench）、FAIL\_TO\_PASS 与 PASS\_TO\_PASS、Verified 人工筛选、Coding Agent 整体流程、故障分层与错误恢复、单条轨迹归因（沿时间、沿链路、先定作用域）、多条轨迹找失败簇 | [ai-agent-note-7.pdf](ai-agent-note-7.pdf) |
| 8 | 设计评测任务和验证器 | 待更新 |

每讲完成后上传一份 PDF，文件名为 `ai-agent-note-N.pdf`。

## 作业

CS329Z 原版作业，我的实现放在单独的分支上，和笔记分开。

| 作业 | 分支 | 进度 | 结果 |
|---|---|---|---|
| HW1 Building an Agent Harness | [`hw1`](https://github.com/ljphaha/agent-notes/tree/hw1) | 代码部分已完成：Part 1（P1–P4）和 Part 2（P5–P15：工具注册表、工具调用协议、Agent 循环、工具箱、文档检索、终端、上下文压缩、跨会话记忆、用户审批与插话、防护规则、模拟用户评测）；书面作业 P17（设计说明）未做 | 邮件优先级 55/60；每日晨报 5/5 天；BM25 18/18；多跳问答 24/25；工具调用协议 live 20/20；文档检索 live 20/20；终端 live 10/10；上下文压缩 live 通过；跨会话记忆 live 3/3；用户交互 15/15；防护规则 live 通过（埋的指令 0/7 被执行）；模拟用户评测 19/20（满分要求 ≥ 16） |
| HW2 Building an Evaluation Task | | 未开始 | |

HW1 的代码在 `hw1` 分支的 [`cs329z_hw1/pipelines/`](https://github.com/ljphaha/agent-notes/tree/hw1/cs329z_hw1/pipelines)（Part 1）和 [`cs329z_hw1/agent/`](https://github.com/ljphaha/agent-notes/tree/hw1/cs329z_hw1/agent)（Part 2），每题的结果和设计要点见该分支的 [README](https://github.com/ljphaha/agent-notes/blob/hw1/README.md)。

## 目录结构

```
preamble.tex          各讲共用的版式设置（字体、配色、代码样式）
ai-agent-note-N.tex   第 N 讲的主文件：引入 preamble 和对应的一章，单独编译出一份 PDF
chapters/             各章正文，每讲一个 .tex 文件
elegantbook.cls       ElegantBook v4.7 模板类文件
LATEX-CHEATSHEET.md   本模板的 LaTeX 语法速查
ai-agent-note-N.pdf   每讲编译好的笔记
```

## 自己编译

需要 XeLaTeX（TeX Live 或 MiKTeX，带 ctex 中文支持）。在仓库根目录运行：

```sh
xelatex -no-shell-escape -interaction=nonstopmode -halt-on-error ai-agent-note-2.tex
```

把文件名里的数字换成要编译的那一讲。每讲单独编译，生成同名的 PDF。新增章节、引用或目录后，再运行一次以更新页码和链接。模板里各种环境和命令的写法见 [LATEX-CHEATSHEET.md](LATEX-CHEATSHEET.md)。

## 致谢与许可

版式来自 [ElegantBook v4.7](https://github.com/ElegantLaTeX/ElegantBook/releases/tag/v4.7)，模板的许可证见 [License](License)。笔记内容是个人学习总结，书和课程的原始内容版权归各自作者所有。
