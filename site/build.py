"""Build the introduction: web pages in docs/ and the top of each README. Usage: python site/build.py"""
import json
import re
import sys
from html import escape as esc
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from content import ALL, PR, REPO
from play_content import PLAY

ROOT = Path(__file__).resolve().parent.parent
BASE = "https://stardatacraft.github.io/understanding-debt-auditor/docs/"
CSS = (Path(__file__).parent / "style.css").read_text(encoding="utf-8")
PLAY_CSS = (Path(__file__).parent / "play.css").read_text(encoding="utf-8")
PLAY_JS = (Path(__file__).parent / "play.js").read_text(encoding="utf-8")
ICON = """<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Crect width='32' height='32' rx='6' fill='%23075e3c'/%3E%3Cpath d='M8 13h16M8 20h16' stroke='%23ffcf3f' stroke-width='4'/%3E%3C/svg%3E">"""
ENTER = ".enter{display:inline-block;background:var(--mark);color:#075e3c;font-weight:650;border-radius:6px;padding:11px 22px;text-decoration:none}"
JS = """document.querySelectorAll('.guess button').forEach(b=>b.addEventListener('click',()=>{
const f=document.querySelector('.guess'),a=document.getElementById('answer');
f.querySelectorAll('button').forEach(x=>{x.setAttribute('aria-pressed',x===b)});
document.getElementById('verdict').textContent=b.dataset.right?a.dataset.right:a.dataset.wrong;a.hidden=false;}))"""


def marks(rows, t):
    out = []
    for r in rows:
        k, m = r["ran"] + r["never"] + r["caught"], r["ran"] + r["never"]
        this = r["project"] == "itsdangerous"
        dots = "".join(f'<i class="{c}{" this" if this and c == "ran" and i == 0 else ""}"></i>' for c, n in (("ran", r["ran"]), ("never", r["never"]), ("caught", r["caught"])) for i in range(n))
        cap = f'<span class="cap">{t["this"]}</span>' if this else ""
        out.append(f'<li><div class="who"><b>{r["project"]}</b> <span>{t["tests"].format(r["tests"])}</span></div>'
                   f'<div><div class="dots" aria-hidden="true">{dots}</div>{cap}</div><div class="n">{t["count"].format(m=m, k=k)}</div></li>')
    return "".join(out)


def diff(a, b):
    return f'<pre><code><span class="old">- {esc(a)}</span>\n<span class="new">+ {esc(b)}</span></code></pre>'


def page(t, rows):
    up = "../" if t["path"] else ""
    suffix = "" if t["lang"] == "en" else "-" + t["lang"][:2]
    k = sum(r["ran"] + r["never"] + r["caught"] for r in rows)
    m = sum(r["ran"] + r["never"] for r in rows)
    nav = "".join(f'<a href="{up}{x["path"] or "./"}" lang="{x["lang"]}" hreflang="{x["lang"]}"{" aria-current=page" if x is t else ""}>{x["name"]}</a>' for x in ALL)
    alt = "".join(f'<link rel="alternate" hreflang="{x["lang"]}" href="{BASE}{x["path"]}">' for x in ALL)
    opts = "".join(f'<button type="button"{" data-right=1" if i == 0 else ""} aria-pressed="false">{o}</button>' for i, o in enumerate(t["opts"]))
    gap = "" if t["lang"] == "zh-CN" else " "
    chart = (f'<ul class="legend"><li><i class="ran"></i>{t["leg"][0]}</li><li><i class="never"></i>{t["leg"][1]}</li><li><i class="caught"></i>{t["leg"][2]}</li></ul>'
             f'<ul class="rows">{marks(rows, t)}</ul>')
    return f"""<!doctype html>
<html lang="{t['lang']}">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{t['title']}</title><meta name="description" content="{esc(t['description'])}">
<meta property="og:title" content="{esc(t['h1'])}"><meta property="og:description" content="{esc(t['description'])}"><meta property="og:image" content="{BASE}img/field-test{suffix}.png">
<link rel="canonical" href="{BASE}{t['path']}">{alt}
{ICON}
<style>{CSS.replace('ASSETS', up + 'assets')}{ENTER}</style>
</head>
<body>
<div class="hero"><header><a class="brand" href="{REPO}">{t['title']}</a><nav aria-label="{t['langs']}">{nav}</nav></header>
<main id="top"><h1>{t['h1']}</h1><dl class="sum">{''.join(f'<div><dt>{a}</dt><dd>{b.format(k=k, m=m)}</dd></div>' for a, b in t['sum'])}</dl></main></div>
<section><h2>{t['real_h']}</h2><p class="prose">{t['real']} <a href="{REPO}/blob/main/docs/FIELD_TEST.md">{t['real_link']}</a></p>
<img class="shot" src="{up}img/field-test{suffix}.png" width="1200" height="{646 if t['lang'] == 'de' else 619}" alt="{esc(t['real_alt'])}"></section>
<section><h2>{t['why_h']}</h2><div class="prose">{''.join(f'<p>{p}</p>' for p in t['why'])}</div></section>
<section><h2>{t['idea_h']}</h2><div class="prose">{''.join(f'<p>{p}</p>' for p in t['idea'])}</div></section>
<div class="demo"><div><p class="line" aria-label="if age &lt;= 0:"><code>if age &lt;<ins>=</ins> 0:</code></p>
<div class="guess"><p><b>{t['ask']}</b></p><div class="opts">{opts}</div></div>
<div id="answer" role="status" hidden data-right="{esc(t['right'])}" data-wrong="{esc(t['wrong'])}"><p><b id="verdict">{t['wrong']}</b>{gap}{t['answer']}</p><p>{t['note']}</p></div>
<noscript><p>{t['wrong']}{gap}{t['answer']}{gap}{t['note']}</p></noscript>
<p class="more"><a class="enter" href="play/">{PLAY[t['lang']]['link']}</a></p></div></div>
<section><h2>{t['did_h']}</h2><ol class="did">{''.join(f'<li><h3>{a}</h3><p>{b}</p></li>' for a, b in t['did'])}</ol></section>
<section><h2>{t['found_h']}</h2>{''.join(f'<div class="found"><h3>{a}</h3><p>{b.format(k=k, m=m)}</p>{chart if i == 0 else ""}</div>' for i, (a, b) in enumerate(t['found']))}</section>
<section class="end"><h2>{t['mean_h']}</h2><div class="prose">{''.join(f'<p>{p}</p>' for p in t['mean'])}</div></section>
<section><h2>{t['use_h']}</h2><p>{t['use']}</p><pre class="run"><code>git clone {REPO}.git
cd understanding-debt-auditor
python -m venv .venv && . .venv/bin/activate
pip install ".[run]"

uda audit path/to/project --python path/to/project/venv/bin/python   {t['c1']}
uda session 10   {t['c2']}</code></pre><p>{t['use2']}</p><p>{t['pr']} <a href="{PR}">{t['pr_link']}</a></p></section>
<section><h2>{t['more_h']}</h2><ul class="links">{''.join(f'<li><a href="{u}">{a}</a></li>' for a, u in t['links'])}</ul></section>
<footer><p>{t['foot']}</p></footer>
<script>{JS}</script>
</body></html>
"""


END = "<!-- The text above comes from site/content.py. Edit it there and run: python site/build.py -->"


def md(x):
    """Inline HTML to Markdown. In Chinese, closing marks must come before the punctuation or GitHub ignores them."""
    x = re.sub(r'<a href="([^"]+)">(.*?)</a>', r"[\2](\1)", re.sub(r"</?code>", "`", x))
    return re.sub(r"<strong>(.*?)([。？]?)</strong>", r"**\1**\2", x)


def intro(t, rows):
    zh, k = t["lang"] == "zh-CN", sum(r["ran"] + r["never"] + r["caught"] for r in rows)
    m, gap = sum(r["ran"] + r["never"] for r in rows), "" if zh else " "
    suffix = "" if t["lang"] == "en" else "-" + t["lang"][:2]
    head = lambda a: f"**{a}**：" if zh else f"**{a}{'' if a.endswith('.') else '.'}** "
    nav = " | ".join(f"**{x['name']}**" if x is t else f"[{x['name']}]({x['readme']})" for x in ALL)
    L = [f"# {t['title']}{'（UDA）' if zh else ' (UDA)'}", "", f"{nav} | [{t['web']}]({BASE}{t['path']}) | [{PLAY[t['lang']]['link']}]({BASE}{t['path']}play/)", "", f"## {t['h1']}", ""]
    L += [f"- {head(a)}{b.format(k=k, m=m)}" for a, b in t["sum"]] + ["", f"## {t['real_h']}", "", f"![{t['real_alt']}](docs/img/field-test{suffix}.png)", "",
          f"{t['real']}{gap}[{t['real_link']}](docs/FIELD_TEST.md)", "", f"## {t['why_h']}", ""]
    for p in t["why"]:
        L += [md(p), ""]
    L += [f"## {t['idea_h']}", ""]
    for p in t["idea"]:
        L += [md(p), ""]
    L += ["```diff", "- if age < 0:", "+ if age <= 0:", "```", "", f"**{t['ask']}**", "", "<details>", f"<summary>{t['show']}</summary>", "",
          f"{t['wrong']}{gap}{t['answer']}{gap}{t['note']}", "", "</details>", "", f"## {t['did_h']}", ""]
    L += [f"{i}. {head(a)}{b}" for i, (a, b) in enumerate(t["did"], 1)] + ["", f"## {t['found_h']}", ""]
    for i, (a, b) in enumerate(t["found"]):
        L += [f"### {i + 1}. {a.rstrip('.')}", "", b.format(k=k, m=m), ""] + ([f"![{t['alt']}](docs/img/{t['img']})", ""] if i == 0 else [])
    L += [f"## {t['mean_h']}", ""]
    for p in t["mean"]:
        L += [md(p), ""]
    return "\n".join(L + [END, ""])
def play(t):
    p, up = PLAY[t["lang"]], "../../" if t["path"] else "../"
    nav = f'<a href="../">{p["back"]}</a>' + "".join(f'<a href="{up}{x["path"]}play/" lang="{x["lang"]}" hreflang="{x["lang"]}"{" aria-current=page" if x is t else ""}>{x["name"]}</a>' for x in ALL)
    alt = "".join(f'<link rel="alternate" hreflang="{x["lang"]}" href="{BASE}{x["path"]}play/">' for x in ALL)
    s = p["s1"]
    # The page computes in the browser; only text is passed on. "<" is escaped so that text cannot end the script element.
    data = json.dumps({**p, "s1": s}, ensure_ascii=False).replace("<", "\\u003c")
    readme = REPO if t["lang"] == "en" else f"{REPO}/blob/main/{t['readme']}"
    return f"""<!doctype html>
<html lang="{t['lang']}">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{p['title']}</title><meta name="description" content="{esc(p['description'])}">
<meta property="og:title" content="{esc(p['title'])}"><meta property="og:description" content="{esc(p['description'])}">
<link rel="canonical" href="{BASE}{t['path']}play/">{alt}
{ICON}
<style>{CSS.replace('ASSETS', up + 'assets')}{PLAY_CSS}</style>
</head>
<body class="play">
<div class="hero"><header><a class="brand" href="../">{t['title']}</a><nav aria-label="{t['langs']}">{nav}</nav></header>
<main id="top"><h1>{p['h1']}</h1>
<p class="line" role="img" aria-label="{esc(p['code_label'])}"><code>idle_for <ins>=</ins> sleep</code></p>
<p class="lead">{p['lead']}</p><noscript><p><b>{p['noscript']}</b></p></noscript></main></div>
<section><p class="q">{s['q']}</p><div id="p1"></div>
<div id="a1" hidden><p class="prose">{s['why']}</p>
<div class="panel"><p><b>{s['play']}</b></p>
<div class="ctl"><label for="waits"><span>{s['waits']}<output id="waits-o" for="waits"></output></span><input type="range" id="waits" min="1" max="4" value="3"></label>
<label for="secs"><span>{s['secs']}<output id="secs-o" for="secs"></output></span><input type="range" id="secs" min="1" max="5" value="2"></label></div>
<div class="two"><span>{s['old']}</span><div class="strip" id="bar-old" aria-hidden="true"></div><b id="n-old"></b><span>{s['new']}</span><div class="strip" id="bar-now" aria-hidden="true"></div><b id="n-now"></b></div>
<p id="v1" role="status"></p></div>
<p class="prose">{s['point']}</p></div></section>
<section id="s2"><h2>{p['s2h']}</h2><p>{p['s2']}</p><div id="round"></div></section>
<section id="s3"><h2>{p['s3h']}</h2><p>{p['s3']}</p><p class="q">{p['q3']}</p><div id="p3"></div>
<div id="a3" hidden><p class="prose">{p['why3']}</p>
<div class="panel"><p><b>{p['play3']}</b></p>
<div class="ctl"><label for="delta"><span>{p['delta']}<output id="delta-o" for="delta"></output></span><input type="range" id="delta" min="0" max="5" step="0.5" value="0"></label></div>
<fieldset><label><input type="radio" name="mode" id="every" checked>{p['all']}</label><label><input type="radio" name="mode" id="only">{p['only']}</label></fieldset>
<ul id="docs"></ul><p class="key"><span>{p['base']}</span><span>{p['extra']}</span></p><p id="v3" role="status"></p></div>
<p class="prose">{p['point3']}</p></div></section>
<section id="s4"><h2>{p['s4h']}</h2><p>{p['s4']}</p>
<div class="tab"><table><thead><tr>{''.join(f'<th scope="col">{c}</th>' for c in p['cols'])}</tr></thead><tbody id="rows"></tbody></table></div>
<p id="first" role="status"></p><p id="cal"></p><p class="small">{p['limit']}</p><p><button type="button" class="plain" id="reset">{p['reset']}</button></p></section>
<section><h2>{p['end_h']}</h2><p>{p['end']}</p><pre class="run"><code>git clone {REPO}.git
cd understanding-debt-auditor
python -m venv .venv && . .venv/bin/activate
pip install ".[run]"

uda audit path/to/project --python path/to/project/venv/bin/python
uda session 10</code></pre>
<ul class="links"><li><a href="{readme}">{p['repo']}</a></li><li><a href="{up}audits/rank_bm25.html">{p['report']}</a></li></ul></section>
<footer><p>{t['foot']}</p></footer>
<script type="application/json" id="t">{data}</script>
<script>{PLAY_JS}</script>
</body></html>
"""


def redirect(target):
    """GitHub Pages publishes this repository from its root, while the pages live in docs/."""
    return f'<!doctype html><meta charset="utf-8"><title>Understanding Debt Auditor</title><meta http-equiv="refresh" content="0; url={target}"><link rel="canonical" href="{target}"><a href="{target}">{target}</a>\n'


def build():
    rows = json.loads((ROOT / "eval/results_status.json").read_text())
    out = {ROOT / "docs" / t["path"] / "index.html": page(t, rows) for t in ALL}
    for t in ALL:
        old = (ROOT / t["readme"]).read_text(encoding="utf-8")
        out[ROOT / t["readme"]] = intro(t, rows) + old.split(END, 1)[1].lstrip("\n").join(["\n", ""])
    out |= {ROOT / "docs" / t["path"] / "play/index.html": play(t) for t in ALL}
    out |= {ROOT / t["path"] / "index.html": redirect(("../docs/" if t["path"] else "docs/") + t["path"]) for t in ALL}
    return out


if __name__ == "__main__":
    for p, text in build().items():
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
        print(p.relative_to(ROOT))
    for d in ("", "docs"):
        (ROOT / d / ".nojekyll").touch()
