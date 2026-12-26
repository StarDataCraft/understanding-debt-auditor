"""Draw docs/img/field-test*.png from output recorded on 26 December 2026. Needs playwright with Chromium."""
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
T = {
    "": dict(h="Both versions pass all 48 tests. Which one is lying?", a="The program as it is", b="One character changed", foot="A waits 0.06 s and B waits 0.05 s, so A should be about 20% slower. Recorded output of evenhand; the change was made in a copy."),
    "-zh": dict(h="两个版本都通过了全部 48 项测试。哪一个在说谎？", a="原来的程序", b="只改了一个字符", foot="A 等 0.06 秒，B 等 0.05 秒，所以 A 应该慢 20% 左右。以上是 evenhand 的真实输出，改动在副本里进行。"),
    "-de": dict(h="Beide Fassungen bestehen alle 48 Tests. Welche lügt?", a="Das Programm, wie es ist", b="Ein Zeichen geändert", foot="A wartet 0,06 s und B 0,05 s, also sollte A etwa 20 % langsamer sein. Aufgezeichnete Ausgabe von evenhand; geändert wurde nur eine Kopie."),
}
CSS = """*{box-sizing:border-box;margin:0}@font-face{font-family:S;src:url(%s/schibsted-grotesk-latin-wght-normal.woff2);font-weight:400 900}@font-face{font-family:M;src:url(%s/jetbrains-mono-latin-wght-normal.woff2);font-weight:100 800}
body{width:1200px;background:#075e3c;color:#fff;font:20px/1.5 S,'Noto Sans CJK SC',sans-serif;padding:48px 52px 40px}h1{font-size:42px;line-height:1.25;margin-bottom:32px;letter-spacing:-.01em}
.g{display:grid;grid-template-columns:1fr 1fr;gap:28px}h2{font-size:21px;font-weight:600;margin-bottom:12px}.t{background:#fff;color:#14231b;padding:24px 26px;font:17px/1.75 M,monospace;font-variant-ligatures:none;border-radius:6px}
.c{color:#4b5f55}.t b{display:block;font-size:62px;line-height:1.25;font-weight:700;letter-spacing:-.03em;margin:8px 0 10px}.ok{color:#075e3c;font-weight:700}mark{background:#ffcf3f;color:#14231b;border-radius:3px;padding:0 2px}p{margin-top:26px;font-size:18px;max-width:62em}"""


def card(title, op, num, interval):
    op = f"<mark>{op}</mark>" if op == "+" else op
    return (f'<div><h2>{title}</h2><div class="t"><div class="c">f"{{(x {op} 1) * 100:+.1f}}%"</div><div style="margin-top:14px">$ evenhand "sleep 0.06" "sleep 0.05"</div>'
            f'<div>time of A relative to B:</div><b>{num}</b><div class="c">95% interval {interval}</div><div style="margin-top:14px">$ pytest</div><div class="ok">48 passed</div></div></div>')


if __name__ == "__main__":
    font = (ROOT / "docs/assets").as_uri()
    with sync_playwright() as p:
        b = p.chromium.launch()
        for suffix, t in T.items():
            f = ROOT / "docs/img/_tmp.html"
            f.write_text(f'<meta charset="utf-8"><style>{CSS % (font, font)}</style><h1>{t["h"]}</h1><div class="g">{card(t["a"], "-", "+19.2%", "+17.3% to +21.0%")}{card(t["b"], "+", "+218.9%", "+217.2% to +220.5%")}</div><p>{t["foot"]}</p>', encoding="utf-8")
            pg = b.new_page(viewport={"width": 1200, "height": 400}, device_scale_factor=2)
            pg.goto(f.as_uri())
            pg.wait_for_timeout(300)
            pg.screenshot(path=str(ROOT / f"docs/img/field-test{suffix}.png"), full_page=True)
            f.unlink()
        b.close()
