"""Draw the result as one static picture: a mark for every decision UDA changed.

Usage: UDA_HOME=... python eval/figure.py OUTPUT_DIR     (writes result.svg, result-zh.svg and result-de.svg)
"""
import sys
from html import escape
from pathlib import Path

from uda import audit as A

PROJECTS = ["rank_bm25", "tenacity", "itsdangerous", "cachetools"]       # fewest tests first
RAN, NEVER = ("silent", "no-effect"), ("not-reached",)
INK, SOFT, HOT, CALM, PAPER, LINE = "#1c2326", "#566268", "#c2410c", "#aeb7bb", "#ffffff", "#d8dee0"
T = {
    "en": dict(title="One character changed. All {n} tests still passed.",
               what=["itsdangerous is a library for signing tokens. With this edit, a token", "checked against a time limit in the second it was signed is rejected."],
               head="Not a rare case: tests missed a change to {m} of {k} decisions",
               sub="Each mark is one decision in the code. UDA changed it in a copy and ran the project's own tests.",
               ran="missed, although tests run the code", never="missed, no test runs the code", ok="caught by a test",
               tests="{} tests", count="{} of {} missed", this="the edit above",
               foot=["Up to 40 decisions per project, one or two edits each. A miss can also mean that the edit makes no difference:",
                     "of 26 misses checked one by one, 24 were shown to be real by a test. Understanding Debt Auditor, 25 December 2026."]),
    "zh": dict(title="只改了一个字符，{n} 个测试仍然全部通过",
               what=["itsdangerous 是一个给令牌签名的库。这样一改，凡是设了有效期、", "又在签名后同一秒内验证的令牌，都会被拒绝。"],
               head="这不是个例：逐一改动 {k} 个决策，测试漏掉了 {m} 个",
               sub="每个标记代表代码里的一个决策。UDA 在副本中改动它，再运行项目自带的测试。",
               ran="漏掉，尽管测试运行到了这段代码", never="漏掉，没有测试运行这段代码", ok="被测试发现",
               tests="{} 个测试", count="{1} 个漏掉 {0} 个", this="就是上面这处改动",
               foot=["每个项目最多测 40 个决策，每个决策改动一到两处。“漏掉”也可能是因为改动本来就没有影响：",
                     "逐一核对了其中 26 处，24 处由测试证实是真实缺口。Understanding Debt Auditor，2026 年 12 月 25 日。"]),
    "de": dict(title="Ein Zeichen geändert. Alle {n} Tests bestanden.",
               what=["itsdangerous ist eine Bibliothek zum Signieren von Tokens. Nun wird ein", "Token mit Zeitlimit abgelehnt, wenn es in derselben Sekunde geprüft wird."],
               head="Kein Einzelfall: Bei {m} von {k} Entscheidungen fiel eine Änderung nicht auf",
               sub="Jede Markierung ist eine Entscheidung im Code. UDA änderte sie in einer Kopie und führte die Tests des Projekts aus.",
               ran="übersehen, obwohl Tests den Code ausführen", never="übersehen, kein Test führt den Code aus", ok="von einem Test bemerkt",
               tests="{} Tests", count="{} von {} übersehen", this="die Änderung oben",
               foot=["Bis zu 40 Entscheidungen je Projekt, je ein oder zwei Eingriffe. „Übersehen“ kann auch heißen, dass die Änderung folgenlos ist:",
                     "Von 26 einzeln geprüften Fällen waren 24 echte Lücken, durch einen Test belegt. Understanding Debt Auditor, 25. Dezember 2026."]),
}


def draw(lang: str) -> str:
    t, out = T[lang], []
    W, H, X, DX, STEP, R = 1600, 1130, 90, 320, 24.6, 8.4
    if lang == "de":
        STEP = 23.4          # the count is wider in German
    sans = "Inter, 'Noto Sans CJK SC', 'Noto Sans SC', 'PingFang SC', 'Microsoft YaHei', 'Segoe UI', sans-serif"
    mono = "'JetBrains Mono', 'DejaVu Sans Mono', Menlo, Consolas, monospace"

    def text(x, y, s, size=24, fill=INK, weight=400, anchor="start", family=sans):
        out.append(f'<text x="{x}" y="{y}" font-family="{family}" font-size="{size}" font-weight="{weight}" fill="{fill}" text-anchor="{anchor}" xml:space="preserve">{escape(s)}</text>')

    def mark(x, y, kind):
        if kind == "ran":
            out.append(f'<circle cx="{x}" cy="{y}" r="{R}" fill="{HOT}"/>')
        elif kind == "never":
            out.append(f'<circle cx="{x}" cy="{y}" r="{R - 1.3}" fill="{PAPER}" stroke="{HOT}" stroke-width="2.6"/>')
        else:
            out.append(f'<circle cx="{x}" cy="{y}" r="{R - 3.4}" fill="{CALM}"/>')

    rows, missed, total = [], 0, 0
    for p in PROJECTS:
        au = A.load(p)
        ds = [d for d in au["decisions"] if d["verification"].get("runs")]
        kind = lambda d: "ran" if d["verification"]["status"] in RAN else "never" if d["verification"]["status"] in NEVER else "ok"
        ds.sort(key=lambda d: ("ran", "never", "ok").index(kind(d)))
        rows.append((p, au["baseline"]["passed"], [(kind(d), d["loc"]["file"].endswith("timed.py") and "age < 0" in d["title"]) for d in ds]))
        missed += sum(kind(d) != "ok" for d in ds)
        total += len(ds)
    n = next(r[1] for r in rows if r[0] == "itsdangerous")

    text(X, 118, t["title"].format(n=n), 50, weight=600)
    out.append(f'<rect x="{X}" y="160" width="430" height="142" rx="8" fill="#f3f5f5"/>')
    text(X + 28, 217, "-  if age < 0:", 32, SOFT, family=mono)
    text(X + 28, 269, "+  if age <= 0:", 32, HOT, 700, family=mono)
    for i, s in enumerate(t["what"]):
        text(X + 474, 219 + i * 40, s, 25)
    out.append(f'<line x1="{X}" x2="{W - X}" y1="356" y2="356" stroke="{LINE}" stroke-width="2"/>')
    text(X, 430, t["head"].format(m=missed, k=total), 36, weight=600)
    text(X, 474, t["sub"], 23, SOFT)
    lx = X
    for k in ("ran", "never", "ok"):
        mark(lx + 10, 522, k)
        text(lx + 30, 530, t[k], 22)
        lx += 30 + (len(t[k]) * (22 if lang == "zh" else 11.2)) + 52
    y = 606
    for p, tests, ds in rows:
        text(X, y + 2, p, 25, weight=600)
        text(X, y + 32, t["tests"].format(tests), 20, SOFT)
        for i, (k, this) in enumerate(ds):
            cx = DX + i * STEP
            mark(cx, y + 6, k)
            if this:
                out.append(f'<circle cx="{cx}" cy="{y + 6}" r="{R + 4.5}" fill="none" stroke="{INK}" stroke-width="2.4"/>')
                out.append(f'<path d="M{cx} {y + 20}V{y + 38}" stroke="{INK}" stroke-width="2"/>')
                text(cx, y + 60, t["this"], 20, anchor="middle")
        text(W - X, y + 14, t["count"].format(sum(k != "ok" for k, _ in ds), len(ds)), 23, anchor="end")
        y += 106
    for i, s in enumerate(t["foot"]):
        text(X, 1050 + i * 31, s, 20, SOFT)
    label = f'{t["title"].format(n=n)} {t["head"].format(m=missed, k=total)}'
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img"><title>{escape(label)}</title><rect width="{W}" height="{H}" fill="{PAPER}"/>{"".join(out)}</svg>\n'


if __name__ == "__main__":
    dst = Path(sys.argv[1])
    dst.mkdir(parents=True, exist_ok=True)
    (dst / "result.svg").write_text(draw("en"), encoding="utf-8")
    (dst / "result-de.svg").write_text(draw("de"), encoding="utf-8")
    (dst / "result-zh.svg").write_text(draw("zh"), encoding="utf-8")
