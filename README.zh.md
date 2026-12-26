# 理解债务审计器（UDA）

**中文** | [Deutsch](README.de.md) | [English](README.md)

**[在网页上阅读这篇介绍](https://stardatacraft.github.io/understanding-debt-auditor/docs/zh/)** | **[动手试一试（可交互）](https://stardatacraft.github.io/understanding-debt-auditor/docs/zh/play/)**

## 测试全部通过。你会发现问题吗？

```diff
- if age < 0:
+ if age <= 0:
```

这一行只多了一个字符。它来自 itsdangerous，一个给令牌签名的 Python 库，比如密码重置链接里就会用到这种令牌。`age` 表示令牌是多少秒之前签的名。

**这个库有 297 个测试。现在会有多少个失败？先猜一猜。**

<details>
<summary>看答案</summary>

**其实一个也没有失败**。297 个测试仍然全部通过。但只要设了有效期，令牌在签名后的同一秒内验证就会被拒绝。这种故障时有时无，很难查。真实的库没有这个错误，改动是在副本里做的。

</details>

## 测试通过，不等于有人理解

想象一栋房子，布线的师傅早已搬走。每盏灯都亮。直到有一天你要改动线路，才发现自己什么都不知道。

如今 AI 写代码、做分析、写论文的速度，超过了任何人阅读的速度。东西能用，于是就用上了。你拥有的，和你能解释、能检查、能修好的，两者之间的差距就是**理解债务**。

你不必理解每一行。你要理解的，是少数既重要、又没有别的东西把关的那几行。

## UDA 怎样找出这几行

1. **改动一处**。UDA 复制你的项目，在副本里只改一个决策，比如一个上限、一个默认值或一项检查。你自己的文件不会变。
2. **运行你的测试**。有测试失败，说明这个决策有人把关。全部通过，说明这里出了错也可能没人发现。
3. **来问你**。没人把关的决策会变成小练习。你先预测改动的后果，再看实际发生了什么。

## 这很常见，测试充分的代码也不例外

![只改了一个字符，297 个测试仍然全部通过。四个项目的 139 个决策中，测试漏掉了 64 个。](docs/img/result-zh.png)

漏掉的改动也可能本来就没有影响。逐一核对了其中 26 处：24 处由测试证实是真实缺口，另外两处不影响结果。

## 怎样才算理解

读到一段好的解释，会让人觉得自己懂了。所以在 UDA 这里，阅读不算数，只有动手做到的才算。

| 方面 | 要回答的问题 | 怎样证明 |
|--|--|--|
| 牵连 | 哪些部分依赖这个决策？ | 从列表里选出来 |
| 因果 | 改了它会怎样？ | 先预测，再对照 |
| 检验 | 怎么知道它错了？ | 写一个能发现错误的测试 |
| 修复 | 毛病出在哪里？ | 在副本里找出故意埋下的错误 |
| 依据 | 当初为什么这样做？ | 指出原文位置，或说明没有给出理由 |

- 在你作答之前，UDA 不对你的理解程度作任何判断。
- 回答“不确定”，不会算作答错。
- 证据会随时间减弱；相关代码一旦改动，证据减半。

## 我们还不知道什么

- **它能不能帮人学会**。还没有人参加过实验。研究方案已经写好，但尚未执行。
- **排序有多准**。在两个预留的测试项目上，最初的前十名只覆盖了事先列出的决策的 17% 和 25%。随机排序是 10% 到 12%。
- **经不经得起独立检验**。工具、事先列出的清单和证实缺口的测试，都出自同一个 AI 模型。
- 它只分析 Python；要安全地运行项目代码，需要 Linux。

## 在你的项目上试一试

需要 Python 3.11 或更高版本。不需要账号、API 密钥或 AI 模型。先克隆本仓库，再运行：

```bash
python -m venv .venv && . .venv/bin/activate
pip install ".[run]"
uda doctor                       # 检查沙箱实际拦住了什么

uda audit path/to/repo --python path/to/project/venv/bin/python
uda session 10                   # 安排接下来的十分钟
uda do EXPERIMENT_ID             # 先看题；提示和答案要主动索取
uda serve                        # 在本机网页中完成同样的操作
uda report --out audit.html      # 只读报告，不含答案
```

`--python` 指向一个装有项目测试依赖和 pytest 的 Python 解释器。

运行项目代码需要 Linux。在 macOS 和 Windows 上请加 `--no-exec`，只做静态分析。UDA 只在 Linux 和 Python 3.13 上测试过。

### 在 pull request 里自动提问

把 [examples/understanding.yml](examples/understanding.yml) 复制到你项目的 `.github/workflows/` 目录，再按项目调整安装依赖的那一行。之后每个 pull request 都会收到一条评论，答案折叠。[看一个真实的例子](https://github.com/StarDataCraft/understanding-debt-auditor/pull/1)。

### 只检查 AI 新写的部分

```bash
uda audit REPO --patch change.diff
```

UDA 会列出它没能读懂的改动，请你自己查看。

## 继续了解

- [执行摘要](docs/EXECUTIVE_SUMMARY_ZH.md)
- [全部命令和复现步骤](README.md#set-up)（英文）
- [理解债务模型和评分规则](docs/MODEL.md)（英文）
- [研究报告：结果、失败和局限](docs/RESEARCH_REPORT.md)（英文）
- [计划中的真人研究](docs/STUDY_PROTOCOL.md)（英文）

以 MIT 许可证开源。
