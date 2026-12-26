"""Build the introduction pages into docs/. Usage: python site/build.py"""
import json
import sys
from html import escape as esc
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from content import ALL, PR, REPO

ROOT = Path(__file__).resolve().parent.parent
BASE = "https://stardatacraft.github.io/understanding-debt-auditor/"
CSS = (Path(__file__).parent / "style.css").read_text(encoding="utf-8")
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
    k = sum(r["ran"] + r["never"] + r["caught"] for r in rows)
    m = sum(r["ran"] + r["never"] for r in rows)
    nav = "".join(f'<a href="{up}{x["path"] or "./"}" lang="{x["lang"]}" hreflang="{x["lang"]}"{" aria-current=page" if x is t else ""}>{x["name"]}</a>' for x in ALL)
    alt = "".join(f'<link rel="alternate" hreflang="{x["lang"]}" href="{BASE}{x["path"]}">' for x in ALL)
    opts = "".join(f'<button type="button"{" data-right=1" if i == 0 else ""} aria-pressed="false">{o}</button>' for i, o in enumerate(t["opts"]))
    return f"""<!doctype html>
<html lang="{t['lang']}">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{t['title']}</title><meta name="description" content="{esc(t['description'])}">
<meta property="og:title" content="{esc(t['h1'])}"><meta property="og:description" content="{esc(t['description'])}"><meta property="og:image" content="{BASE}img/result{'' if t['lang'] == 'en' else '-' + t['lang'][:2]}.png">
<link rel="canonical" href="{BASE}{t['path']}">{alt}
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Crect width='32' height='32' rx='6' fill='%23075e3c'/%3E%3Cpath d='M8 13h16M8 20h16' stroke='%23ffcf3f' stroke-width='4'/%3E%3C/svg%3E">
<style>{CSS.replace('ASSETS', up + 'assets')}</style>
</head>
<body>
<div class="hero"><header><a class="brand" href="{REPO}">{t['title']}</a><nav aria-label="{t['langs']}">{nav}</nav></header>
<main id="top"><h1>{t['h1']}</h1>
<p class="line" aria-label="if age &lt;= 0:"><code>if age &lt;<ins>=</ins> 0:</code></p>
<p class="lead">{t['lead']}</p>
<div class="guess"><p><b>{t['ask']}</b></p><div class="opts">{opts}</div></div>
<div id="answer" role="status" hidden data-right="{esc(t['right'])}" data-wrong="{esc(t['wrong'])}"><p><b id="verdict">{t['wrong']}</b>{'' if t['lang'] == 'zh-CN' else ' '}{t['answer']}</p><p>{t['note']}</p></div>
<noscript><p>{t['wrong']} {t['answer']} {t['note']}</p></noscript></main></div>
<section><h2>{t['debt_h']}</h2><div class="prose">{''.join(f'<p>{p}</p>' for p in t['debt'])}</div></section>
<section><h2>{t['how_h']}</h2><ol class="steps">{''.join(f'<li><h3>{a}</h3><p>{b}</p></li>' for a, b in t['how'])}</ol></section>
<section class="wide"><h2>{t['res_h']}</h2><p>{t['res'].format(k=k, m=m)}</p>
<ul class="legend"><li><i class="ran"></i>{t['leg'][0]}</li><li><i class="never"></i>{t['leg'][1]}</li><li><i class="caught"></i>{t['leg'][2]}</li></ul>
<ul class="rows">{marks(rows, t)}</ul><p class="small">{t['res_note']}</p></section>
<section><h2>{t['try_h']}</h2><p>{t['try_p']}</p><div class="pair">{''.join(f'<div>{diff(a, b)}<p>{c}</p></div>' for a, b, c in t['edits'])}</div>
<details><summary>{t['show']}</summary><p>{t['try_a']}</p></details>
<p>{t['pr']} <a href="{PR}">{t['pr_link']}</a></p></section>
<section><h2>{t['deep_h']}</h2><p>{t['deep']}</p><div class="tab"><table><thead><tr>{''.join(f'<th scope="col">{h}</th>' for h in t['dim_head'])}</tr></thead>
<tbody>{''.join(f'<tr><th scope="row">{a}</th><td>{b}</td><td>{c}</td></tr>' for a, b, c in t['dims'])}</tbody></table></div><ul class="prose">{''.join(f'<li>{r}</li>' for r in t['rules'])}</ul></section>
<section><h2>{t['lim_h']}</h2><ul class="prose">{''.join(f'<li>{r}</li>' for r in t['lim'])}</ul></section>
<section><h2>{t['start_h']}</h2><p>{t['start']}</p><pre class="run"><code>git clone {REPO}.git
cd understanding-debt-auditor
python -m venv .venv && . .venv/bin/activate
pip install ".[run]"

uda audit path/to/project --python path/to/project/venv/bin/python   {t['c1']}
uda session 10   {t['c2']}</code></pre>
<ul class="links">{''.join(f'<li><a href="{u}">{a}</a></li>' for a, u in t['links'])}</ul></section>
<footer><p>{t['foot']}</p></footer>
<script>{JS}</script>
</body></html>
"""


def build():
    rows = json.loads((ROOT / "eval/results_status.json").read_text())
    return {ROOT / "docs" / t["path"] / "index.html": page(t, rows) for t in ALL}


if __name__ == "__main__":
    for p, text in build().items():
        p.parent.mkdir(exist_ok=True)
        p.write_text(text, encoding="utf-8")
        print(p.relative_to(ROOT))
    (ROOT / "docs/.nojekyll").touch()
