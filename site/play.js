/* Everything here is computed, nothing is scripted: both versions of each function really run, and the ranking uses the
   formula of rank_bm25's BM25Plus. Exported for tests/test_site.py. */
const logic = {
  idle: (n, s) => ({ old: n * s, now: s }),
  rounds: [
    { old: x => x >= 50 ? 0 : 5, now: x => x > 50 ? 0 : 5, code: ["return 0 if total >= 50 else 5", "return 0 if total > 50 else 5"], start: 60, equal: false },
    { old: w => w === null || w === 0, now: w => w === null && w === 0, code: ["return wait is None or wait == 0", "return wait is None and wait == 0"], choices: [["5", 5], ["1", 1], ["0", 0], ["None", null]], equal: false },
    { old: x => x < 0 ? 0 : x, now: x => x <= 0 ? 0 : x, code: ["return 0 if x < 0 else x", "return 0 if x <= 0 else x"], start: 1, equal: true },
  ],
  docs: ["agent agent agent tools", "how one agent keeps its memory over many long days of work", "memory test", "weather in tokyo today"],
  query: ["agent", "memory"],
  bm25plus(delta, onlyMatching) {
    const D = logic.docs.map(d => d.split(" ")), N = D.length, avg = D.reduce((a, d) => a + d.length, 0) / N, k1 = 1.5, b = 0.75;
    return D.map(d => {
      let base = 0, extra = 0;
      for (const q of logic.query) {
        const df = D.filter(x => x.includes(q)).length, idf = Math.log((N + 1) / df), f = d.filter(w => w === q).length;
        base += idf * f * (k1 + 1) / (k1 * (1 - b + b * d.length / avg) + f);
        if (!onlyMatching || f) extra += idf * delta;
      }
      return { base, extra, score: base + extra };
    });
  },
  order: rows => rows.map((r, i) => i).sort((a, b) => rows[b].score - rows[a].score || a - b),
  /* Same rules as src/uda/evidence.py: strength x (1 - chance); a wrong answer supports nothing new. */
  state(a) {
    if (!a) return "unknown";
    if (!a.ok) return a.sure === 2 ? "mis" : "notyet";
    const w = a.kind === "test" ? 0.8 : 0.6 * (1 - 1 / 3);
    return w >= 0.45 ? "demo" : "partial";
  },
};
if (typeof module !== "undefined") module.exports = logic;
else (() => {
  const T = JSON.parse(document.getElementById("t").textContent), $ = id => document.getElementById(id);
  const fill = (s, v) => s.replace(/\{(\w+)\}/g, (_, k) => v[k]);
  const el = (tag, props = {}, ...kids) => { const e = Object.assign(document.createElement(tag), props); e.append(...kids); return e; };
  const num = x => (Math.round(x * 100) / 100).toLocaleString(document.documentElement.lang);
  const log = [null, null, null, null, null];

  function predict(box, options, right, index, after) {
    const row = el("div", { className: "opts" }), more = el("div", { className: "sure", hidden: true }), out = el("p", { className: "verdict" });
    out.setAttribute("role", "status");
    let chosen = null;
    const all = options.map((o, i) => {
      const b = el("button", { type: "button", textContent: o, onclick() { if (log[index]) return; chosen = i; all.forEach(x => x.setAttribute("aria-pressed", x === b)); more.hidden = false; } });
      b.setAttribute("aria-pressed", "false");
      return b;
    });
    more.append(el("p", {}, el("b", { textContent: T.sure })), el("div", { className: "opts" }, ...T.sures.map((s, i) => el("button", { type: "button", textContent: s, onclick() {
      if (log[index]) return;
      const ok = chosen === right;
      log[index] = { kind: "prediction", ok, sure: i };
      all.forEach((x, j) => { x.disabled = true; if (j === right) x.classList.add("truth"); });
      more.hidden = true;
      out.textContent = ok ? T.right : T.wrong;
      after.hidden = false;
      ledger();
      out.tabIndex = -1; out.focus({ preventScroll: true });
    } }))));
    row.append(...all);
    box.append(row, more, out);
  }

  /* 1. adding or overwriting */
  predict($("p1"), T.s1.opts, 1, 0, $("a1"));
  function idle() {
    const n = +$("waits").value, s = +$("secs").value, r = logic.idle(n, s), scale = 100 / 20;
    $("waits-o").textContent = n; $("secs-o").textContent = s;
    const strip = (id, count, faded) => $(id).replaceChildren(...Array.from({ length: count }, (_, i) => { const e = el("span", { textContent: s }); e.style.width = s * scale + "%"; if (faded && i < count - 1) e.className = "lost"; return e; }));
    strip("bar-old", n, false); strip("bar-now", n, true);
    $("n-old").textContent = fill(T.s1.unit, { n: r.old }); $("n-now").textContent = fill(T.s1.unit, { n: r.now });
    $("v1").textContent = r.old === r.now ? fill(T.s1.same, { n: r.old }) : fill(T.s1.differ, { a: r.old, b: r.now });
    $("v1").className = "say " + (r.old === r.now ? "quiet" : "loud");
  }
  ["waits", "secs"].forEach(i => $(i).addEventListener("input", idle));

  /* 2. be the test */
  let round = 0;
  function play(i) {
    round = i;
    const R = logic.rounds[i], t = T.rounds[i], box = $("round");
    let value = R.choices ? R.choices[0][1] : R.start, n = 0, over = false;
    const say = el("p", { className: "say", hidden: true }), why = el("div", { className: "why", hidden: true }), count = el("span", { className: "count" });
    say.setAttribute("role", "status");
    let field;
    if (R.choices) {
      field = el("div", { className: "opts small" });
      R.choices.forEach(([label, v], k) => { const b = el("button", { type: "button", textContent: label, onclick() { value = v; [...field.children].forEach(x => x.setAttribute("aria-pressed", x === b)); } }); b.setAttribute("aria-pressed", k === 0); field.append(b); });
      field.setAttribute("role", "group"); field.setAttribute("aria-label", t.field);
    } else {
      field = el("input", { type: "number", id: "num", value: R.start, step: "any", oninput() { value = parseFloat(this.value); }, onkeydown(e) { if (e.key === "Enter") run.click(); } });
    }
    const finish = (ok, text) => {
      over = true; run.disabled = none.disabled = true;
      log[i + 1] = { kind: "test", ok, tries: n };
      say.textContent = text; say.className = "say " + (ok ? "win" : "quiet"); say.hidden = false;
      why.innerHTML = t.why; why.hidden = false;
      why.append(el("p", {}, el("button", { type: "button", className: "go", textContent: i < 2 ? T.next : T.last, onclick() { if (i < 2) { play(i + 1); $("round").querySelector("h3").focus(); } else $("s3").scrollIntoView(); } })));
      ledger();
    };
    const run = el("button", { type: "button", className: "go", textContent: T.run, onclick() {
      if (over || !R.choices && !Number.isFinite(value)) return;
      n++; count.textContent = fill(T.tries, { n });
      const a = R.old(value), b = R.now(value), got = fill(T.got, { a: String(a), b: String(b) }) + " ";
      if (a !== b) finish(true, got + T.caught);
      else { say.textContent = got + T.nope; say.className = "say quiet"; say.hidden = false; }
    } });
    const none = el("button", { type: "button", className: "plain", textContent: T.none, onclick() {
      if (over) return;
      n++; count.textContent = fill(T.tries, { n });
      if (R.equal) finish(true, t.nowhy); else { say.textContent = T.giveup_wrong; say.className = "say quiet"; say.hidden = false; }
    } });
    const h = el("h3", { textContent: `${i + 1}/3 ${t.name}`, tabIndex: -1 });
    const code = (label, c, cls) => el("div", {}, el("p", { className: "tag", textContent: label }), el("pre", { className: cls }, el("code", { textContent: c })));
    box.replaceChildren(h, el("p", { textContent: t.say }), el("div", { className: "pair" }, code(T.was, R.code[0], ""), code(T.now, R.code[1], "changed")),
      el("p", { className: "have" }, el("b", { textContent: T.have + (document.documentElement.lang === "zh-CN" ? "：" : ": ") }), t.tests.join(document.documentElement.lang === "zh-CN" ? "；" : "; ")),
      el("div", { className: "try" }, el(R.choices ? "span" : "label", R.choices ? { textContent: t.field } : { textContent: t.field, htmlFor: "num" }), field, run, none, count), say, why);
  }

  /* 3. the knob */
  predict($("p3"), T.opts3, 0, 4, $("a3"));
  function rank() {
    const d = +$("delta").value, only = $("only").checked, rows = logic.bm25plus(d, only), order = logic.order(rows), start = logic.order(logic.bm25plus(0, false));
    $("delta-o").textContent = num(d);
    rows.forEach((r, i) => {
      const li = $("docs").children[i], place = order.indexOf(i) + 1, was = start.indexOf(i) + 1;
      li.querySelector(".place").textContent = place;
      li.classList.toggle("moved", place !== was);
      li.querySelector(".b").style.width = r.base / 11 * 100 + "%"; li.querySelector(".x").style.width = r.extra / 11 * 100 + "%";
      li.querySelector(".num").textContent = r.score.toFixed(2);
    });
    const same = order.join() === start.join();
    $("v3").textContent = same ? T.flat : fill(T.moved, { d: logic.docs[order[0]] });
    $("v3").className = "say " + (same ? "quiet" : "loud");
  }
  $("docs").append(...logic.docs.map(d => {
    const words = d.split(" ").flatMap((w, i) => [i ? " " : "", logic.query.includes(w) ? el("mark", { textContent: w }) : w]);
    return el("li", {}, el("span", { className: "place" }), el("div", {}, el("span", { className: "doc" }, ...words), el("div", { className: "bar" }, el("span", { className: "b" }), el("span", { className: "x" }))), el("span", { className: "num" }));
  }));
  $("delta").addEventListener("input", rank);
  document.querySelectorAll("input[name=mode]").forEach(x => x.addEventListener("change", rank));

  /* 4. the record */
  function ledger() {
    const st = log.map(logic.state);
    $("rows").replaceChildren(...T.items.map((name, i) => {
      const a = log[i], did = !a ? T.todo : a.kind === "test" ? (logic.rounds[i - 1].equal ? T.ok : fill(T.tests_try, { n: a.tries === 1 ? T.tries1 : fill(T.triesn, { n: a.tries }) })) : `${a.ok ? T.ok : T.bad}${document.documentElement.lang === "zh-CN" ? "，" : ", "}${T.sures[a.sure].toLowerCase()}`;
      const tr = el("tr", {}, el("th", { scope: "row", textContent: name }), el("td", { textContent: did }), el("td", {}, el("i", { className: "st " + st[i] }), T[st[i]]));
      return tr;
    }));
    const worst = ["mis", "notyet", "unknown", "partial"].map(s => st.indexOf(s)).find(i => i >= 0);
    $("first").textContent = worst === undefined ? T.done : fill(T.first, { x: T.items[worst] });
    const certain = log.filter(a => a && a.sure === 2);
    $("cal").textContent = certain.length ? fill(T.cal, { c: certain.length, r: certain.filter(a => a.ok).length }) : "";
  }
  $("reset").addEventListener("click", () => { location.hash = ""; scrollTo(0, 0); location.reload(); });
  idle(); play(0); rank(); ledger();
  window.uda = { log };
})();
