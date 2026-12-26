"""Build the predict-then-turn-the-page booklet (A5, 8 pages, Chinese and English). Needs playwright with Chromium.

Questions sit on odd pages and answers overleaf, so a printed copy cannot show both at once. Every number comes from
docs/RESEARCH_REPORT.md or eval/check_findings.py; the scores for delta were computed with rank_bm25 at 47aa3dd.
"""
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

DOCS = ["agent memory agent", "agent tools", "memory", "weather today in tokyo"]
SCORES = {0: [2.071, 1.007, 1.255, 0.0], 1: [3.903, 2.839, 3.088, 1.833], 5: [11.233, 10.170, 10.418, 9.163]}
INKS = ["#16191d", "#c8371b", "#2456a6", "#8b9097"]

ZH = dict(
    lang="zh-CN", title="先猜，再翻页",
    q1h="假如 AI 改错一个符号，<br>会有几项测试失败？", q1p="tenacity 是一个常用的 Python 重试库。这一行统计重试时一共等了多久。", q1n="能运行的测试共 184 项。",
    guess1="我猜", unit1="项", turn="写下答案，再翻页",
    a1big="0", a1h="没有一项测试发现它。", a1p="一次任务尝试四次，中间等三回，每回 2 秒。统计本该是 6 秒，改动后只剩最后一回。（这处改动是我们故意做的实验，不是真实事故。）",
    a1rows=("原代码", "改动后", "秒"), a1end="测试全绿，说明没有触发已知的警报。这个数字对不对，得有人真的懂才看得出来。",
    q2h="把 delta 从 1 调到 5，<br>哪些文档的排名会变？", q2p="rank_bm25 常用在检索增强（RAG）里。这是它的 BM25Plus 打分公式，delta 是留给你调的参数。",
    q2n="检索词：agent、memory。四篇文档：", guess2="我猜会变的是", 
    a2big="都不变", a2h="每篇文档加的分一样多。", a2p="delta 对所有文档都生效，连不含检索词的那篇也加。分数整体右移，间距和次序不动。",
    a2axis="得分", a2end="随机试了 300 组语料，每一组都是这样。在这份实现里调 delta，影响不了排序。UDA 指出这个函数没有任何测试运行过，问题是人读代码时发现的。",
    mh="先猜，是为了知道自己哪里不懂", mp="读解释时，人很容易觉得自己懂了。先写下预测，再看代码真实运行的结果，懂没懂当场就清楚。UDA 就是这样工作的：",
    steps=[("找", "从代码、补丁或论文里挑出少数影响大、又难验证的决策。"), ("改", "在隔离沙箱里真的改一处，运行并记录结果。"), ("问", "先请你预测，再给你看发生了什么。"), ("记", "只有你的作答算证据。没答过就写“未知”，看过解释也不算懂。")],
    wh="它就在你写代码的地方", wp="不用打开网站。每次改动之后，只问一个问题。",
    ways=[("终端", "uda ask", "针对刚刚的改动，出一道题。"), ("AI 助手", "uda mcp", "助手改完代码，把题转给你。你作答之前，它收到的内容里没有答案。"), ("合并请求", "GitHub Action", "自动留一条评论，答案折叠着。它不会拦住合并。")],
    exh="真实的一次", ex="tenacity 的提交 b6201ec 修了一处判断。UDA 问：如果把 <code>or</code> 换成 <code>and</code>，<code>wait</code> 是 <code>None</code> 时返回什么？",
    lh="我们还不知道的", lims=[("它能让人学得更快吗？", "不知道。还没有做过人的实验，方案已经写好。"), ("它挑的决策对吗？", "证据偏弱。用风险分去预测后来修过的缺陷，平均 AUC 是 0.582，只看函数长度是 0.687。"), ("它报告的漏测是真的吗？", "大多是。抽查 26 处，24 处写出了能证明漏测的测试；另外两处，改前改后的行为应该没有区别。"), ("谁做的评估？", "设计、实现和评估出自同一个 AI，需要外人来检验。")],
    bh="轮到你的代码了", bp="挑一个最近由 AI 改过的仓库，花五分钟。", bn="需要 Python 3.11 以上，不需要 API 密钥。目前在 Linux 上测试过。", name="Understanding Debt Auditor", foot="数据来自项目内的研究报告与评估脚本。引用代码：tenacity、rank_bm25（Apache-2.0）。")
EN = dict(
    lang="en", title="Guess, then turn the page",
    q1h="Suppose an AI gets one symbol wrong. How many tests fail?", q1p="tenacity is a popular Python library for retrying failed calls. This line adds up the time spent waiting.", q1n="184 tests can run.",
    guess1="My guess:", unit1="tests", turn="Write it down, then turn the page",
    a1big="0", a1h="No test noticed.", a1p="A job tries four times and waits 2 seconds in between, three times over. The total should be 6 seconds. After the change, only the last wait is left. (We made this change on purpose, as an experiment.)",
    a1rows=("Original", "Changed", "s"), a1end="Passing tests mean that no known alarm went off. Whether the number is right takes someone who understands it.",
    q2h="Raise delta from 1&nbsp;to&nbsp;5. Which documents change rank?", q2p="rank_bm25 is often used for retrieval in RAG systems. This is its BM25Plus score, and delta is a parameter you are meant to tune.",
    q2n="Query: agent, memory. Four documents:", guess2="My guess:",
    a2big="None", a2h="Every document gains the same amount.", a2p="delta is added for all documents, even the one without a query word. All scores shift right. Gaps and order stay as they were.",
    a2axis="score", a2end="The same held in all 300 random collections we tried. In this implementation, tuning delta cannot change a ranking. UDA pointed out that no test runs this function; a reader then found the problem.",
    mh="Guessing first shows you what you don't know", mp="Reading an explanation easily feels like understanding. Write a prediction, then watch the code run, and you find out on the spot. That is how UDA works:",
    steps=[("Find", "Pick the few decisions in code, a patch or a paper that matter most and are hard to verify."), ("Change", "Alter one of them for real in an isolated sandbox, and record what happens."), ("Ask", "Get your prediction first, then show the outcome."), ("Record", "Only your answers count as evidence. Untested means unknown, and reading an explanation proves nothing.")],
    wh="It works where you write code", wp="No website to open. One question after each change.",
    ways=[("Terminal", "uda ask", "One question about what you just changed."), ("AI assistant", "uda mcp", "The assistant passes you a question after editing. What it receives leaves out the answer until you reply."), ("Pull request", "GitHub Action", "Leaves a comment with the answer folded away. It never blocks a merge.")],
    exh="A real one", ex="Commit b6201ec in tenacity fixed a condition. UDA asked: if <code>or</code> became <code>and</code>, what would it return when <code>wait</code> is <code>None</code>?",
    lh="What we don't know yet", lims=[("Do people learn faster with it?", "Unknown. No human study has been run. The protocol is written."), ("Does it pick the right decisions?", "The evidence is weak. Its risk score predicted later bug fixes with a mean AUC of 0.582. Function length alone reached 0.687."), ("Are the test gaps it reports real?", "Mostly. Of 26 we checked, 24 were proved by writing a test. In the other two, the change most likely makes no difference."), ("Who evaluated it?", "The same AI designed, built and evaluated it. It needs outside review.")],
    bh="Now try your own code", bp="Pick a repository an AI changed recently. Give it five minutes.", bn="Needs Python 3.11 or newer and no API key. Tested on Linux so far.", name="Understanding Debt Auditor", foot="Figures come from the project's research report and evaluation scripts. Code quoted from tenacity and rank_bm25 (Apache-2.0).")

CSS = """
@page{size:420pt 595pt;margin:0}*{box-sizing:border-box;margin:0;padding:0}
body{font-family:'Noto Sans CJK SC',sans-serif;color:#16191d;font-size:11.5pt;line-height:1.7;text-wrap:pretty;-webkit-print-color-adjust:exact}
.p{width:420pt;height:595pt;padding:15mm 14mm 13mm;position:relative;break-after:page;display:flex;flex-direction:column;background:#fff;overflow:hidden}
.p:last-child{break-after:auto}.q{background:#ffc928}.p>.end{margin-top:auto}
h1{font-size:25pt;line-height:1.28;font-weight:900;text-wrap:balance}h2{font-size:18pt;line-height:1.35;font-weight:900;text-wrap:balance}
.lead{margin-top:5mm}.code{font:9.5pt/1.75 'DejaVu Sans Mono','Noto Sans CJK SC',monospace;white-space:pre;background:#16191d;color:#f4f4f2;padding:5mm;margin-top:7mm}
.code .m{color:#ff9d8a}.code .a{color:#8fe0a8}.code b{color:#ffc928;font-weight:700}code{font-family:'DejaVu Sans Mono',monospace;font-size:.92em}
.guess{display:flex;align-items:flex-end;gap:3mm;font-size:14pt;font-weight:700;margin-top:auto}.guess i{flex:1;border-bottom:.5mm solid #16191d;height:9mm}
.turn{display:flex;justify-content:flex-end;font-size:10pt;margin-top:7mm;font-weight:500}
.big{font-size:104pt;line-height:1;font-weight:900;letter-spacing:-.03em;margin-left:-1.5mm}.big.w{font-size:62pt;line-height:1.15}
.bars{margin-top:9mm;display:grid;grid-template-columns:auto 1fr;gap:3mm 4mm;align-items:center}.bar{display:flex;align-items:center;gap:3mm;font-weight:700}.bar i{display:block;height:9mm;background:#16191d}.bar.x i{background:#c8371b}
.docs{margin-top:2mm;font:9.5pt/1.8 'DejaVu Sans Mono',monospace;list-style:none}.docs span{display:inline-block;width:3mm;height:3mm;border-radius:50%;margin-right:2.5mm;vertical-align:-.3mm}
.steps{margin-top:8mm;display:grid;grid-template-columns:auto 1fr;gap:9mm 8mm;align-items:baseline}.steps b{font-size:22pt;font-weight:900;line-height:1.2}
.ways{margin-top:7mm}.ways div{padding:4mm 0;border-top:.3mm solid #16191d}.ways strong{font-weight:700}.ways .h{display:flex;justify-content:space-between;align-items:baseline}.ways .c{font:700 9.5pt/1.9 'DejaVu Sans Mono',monospace}
.lims{margin-top:7mm}.lims dt{font-weight:900;font-size:14pt;margin-top:9mm}.small{font-size:8pt;line-height:1.6;color:#4c535b}.q .small{color:#16191d}
"""


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;")


def shift_chart(t):
    x = lambda v: 24 + v * 8.0
    y = {0: 9, 1: 27, 5: 45}
    o = ['<svg viewBox="0 0 120 58" style="width:100%;margin-top:7mm">']
    for i, ink in enumerate(INKS):
        pts = " ".join(f"{x(SCORES[d][i]):.1f},{y[d]}" for d in y)
        o.append(f'<polyline points="{pts}" fill="none" stroke="{ink}" stroke-width=".5" opacity=".55"/>')
    for d in y:
        o.append(f'<line x1="24" x2="118" y1="{y[d]}" y2="{y[d]}" stroke="#c9cdd2" stroke-width=".25"/><text x="0" y="{y[d] + 1.3}" font-size="3.7" font-weight="700">delta = {d}</text>')
        o += [f'<circle cx="{x(SCORES[d][i]):.1f}" cy="{y[d]}" r="1.7" fill="{INKS[i]}"/>' for i in range(4)]
    o += [f'<text x="{x(v)}" y="55" font-size="3.2" text-anchor="middle" fill="#4c535b">{v}</text>' for v in (0, 2, 4, 6, 8, 10)]
    return "".join(o) + f'<text x="118" y="55" font-size="3.2" text-anchor="end" fill="#4c535b">{t["a2axis"]}</text></svg>'


def pages(t):
    docs = '<ul class="docs">' + "".join(f'<li><span style="background:{c}"></span>{d}</li>' for c, d in zip(INKS, DOCS)) + "</ul>"
    guess = lambda a, b="": f'<div class="guess">{a}<i></i>{b}</div><div class="turn">{t["turn"]} →</div>'
    formula = esc("score += idf(q) * (") + "<b>delta</b>" + esc(" +\n    q_freq * (k1 + 1)\n    / (k1 * (1 - b + b * len / avg_len)\n       + q_freq))")
    return f"""<!DOCTYPE html><html lang="{t['lang']}"><head><meta charset="utf-8"><title>{t['title']}</title><style>{CSS}</style></head><body>
<section class="p q"><h1>{t['q1h']}</h1><p class="lead">{t['q1p']}</p><div class="code"><span class="m">- self.statistics["idle_for"] += sleep</span>
<span class="a">+ self.statistics["idle_for"]  = sleep</span></div><p class="lead">{t['q1n']}</p>{guess(t['guess1'], t['unit1'])}</section>
<section class="p"><div class="big">{t['a1big']}</div><h2>{t['a1h']}</h2><p class="lead">{t['a1p']}</p>
<div class="bars"><span>{t['a1rows'][0]}</span><div class="bar"><i style="width:72mm"></i>6 {t['a1rows'][2]}</div><span>{t['a1rows'][1]}</span><div class="bar x"><i style="width:24mm"></i>2 {t['a1rows'][2]}</div></div><p class="end">{t['a1end']}</p></section>
<section class="p q"><h1>{t['q2h']}</h1><p class="lead">{t['q2p']}</p><div class="code">{formula}</div><p class="lead">{t['q2n']}</p>{docs}{guess(t['guess2'])}</section>
<section class="p"><div class="big w">{t['a2big']}</div><h2>{t['a2h']}</h2><p class="lead">{t['a2p']}</p>{shift_chart(t)}{docs}<p class="end">{t['a2end']}</p></section>
<section class="p"><h2>{t['mh']}</h2><p class="lead">{t['mp']}</p><div class="steps">{''.join(f'<b>{a}</b><p>{b}</p>' for a, b in t['steps'])}</div></section>
<section class="p"><h2>{t['wh']}</h2><p class="lead">{t['wp']}</p><div class="ways">{''.join(f'<div><div class="h" style="border:0;padding:0"><strong>{a}</strong><span class="c">{c}</span></div><p>{b}</p></div>' for a, c, b in t['ways'])}</div>
<div class="end"><strong>{t['exh']}</strong><p>{t['ex']}</p><div class="code" style="margin-top:3mm"><span class="m">- return wait is None or  wait == 0</span>
<span class="a">+ return wait is None and wait == 0</span></div></div></section>
<section class="p"><h2>{t['lh']}</h2><dl class="lims">{''.join(f'<dt>{a}</dt><dd>{b}</dd>' for a, b in t['lims'])}</dl></section>
<section class="p q"><h1>{t['bh']}</h1><p class="lead">{t['bp']}</p><div class="code">pip install ".[run]"
cd your-repository
uda ask</div><p class="lead">{t['bn']}</p><div class="end"><strong>{t['name']}</strong><p class="small">{t['foot']}</p></div></section></body></html>"""


if __name__ == "__main__":
    out = Path(sys.argv[1])
    with sync_playwright() as p:
        b = p.chromium.launch()
        for name, t in (("zh", ZH), ("en", EN)):
            pg = b.new_page()
            pg.set_content(pages(t))
            pg.pdf(path=str(out / f"predict_first.{name}.pdf"), prefer_css_page_size=True, print_background=True)
        b.close()
