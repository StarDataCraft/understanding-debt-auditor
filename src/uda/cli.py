"""Command line interface."""
from __future__ import annotations

import argparse
import json
import os
import sys
import textwrap
from pathlib import Path

from . import __version__, audit as A, evidence, extract, graph, llm, report, sandbox, score
from .assess import Assessor
from .evidence import Store


def last_project() -> str:
    found = sorted((evidence.home() / "projects").glob("*/audit.json"), key=lambda p: p.stat().st_mtime)
    if not found:
        raise FileNotFoundError("There is no saved audit yet. Run `uda audit PATH` first.")
    return json.loads(found[-1].read_text(encoding="utf-8"))["project"]


def wrap(s: str, ind: str = "  ") -> str:
    return "\n".join(textwrap.fill(ln, 100, initial_indent=ind, subsequent_indent=ind, break_long_words=False, break_on_hyphens=False) if ln.strip() else "" for ln in s.split("\n"))


def show_queue(a: Assessor, n: int) -> None:
    q = a.queue()
    if all(r["provisional"] for r in q):
        print("Provisional: no understanding evidence recorded. This order reflects the artifact only, not what you know.\n")
    for i, r in enumerate(q[:n], 1):
        d = r["decision"]
        more = f"  (+{len(r['siblings'])} similar)" if r["siblings"] else ""
        print(f"{i:>2}. {d.title}{more}\n    {d.id}  {d.loc}  risk {d.risk['band']}, rank {d.risk['rank_low']}–{d.risk['rank_high']} of {len(a.decisions)}")
        print(f"    tests: {report.STATUS_TEXT[d.risk['verification_status']]}; reason: {d.risk['rationale_level']}; "
              + ("evidence: none yet" if r["provisional"] else "evidence: " + ", ".join(f"{k} {v['state']}" for k, v in r["dimensions"].items() if v["n"])))


def show_exp(a: Assessor, e: dict) -> None:
    v = a.view(e)
    print(f"{v['title']}\n{v['id']}  {v['type']}  {v['dimension']}  about {v['minutes']} min\n")
    print(f"Concept: {v['concept']}\nYou need: {v['prior']}\n\n{wrap(v['action'], '')}\n")
    for i, it in enumerate(v["items"], 1):
        print(f"({i}) {wrap(it['prompt'], '    ').lstrip()}\n    options: " + ", ".join(k if k == t else f"{k} ({t})" for k, t in it["options"].items()) + ", unsure\n")
    print(f"How it is checked: {v['verification'].splitlines()[0]}")
    for h in v["hints"]:
        print(f"Hint shown: {h}")


def show_result(r: dict) -> None:
    print(f"\n{r['outcome'].capitalize()}. {r['feedback']}")
    if r.get("weight"):
        print(f"\nEvidence recorded (weight {r['weight']})" + (", as a delayed re-test" if r.get("delayed") else "") + (", as transfer to new code" if r.get("transfer") else "") + ".")
    if r.get("state"):
        print(f"State now: {r['state']}")


def ask(a: Assessor, e: dict) -> None:
    """Interactive attempt: the question comes first, help only on request."""
    show_exp(a, e)
    if e["type"] in ("test-writing", "counterexample", "failure-injection"):
        how = "--file YOUR_TEST.py" if e["type"] != "failure-injection" else "--answer FILE:LINE   (or --dir REPAIRED_COPY)"
        print(f"\nWhen ready: uda do {e['id']} {how}")
        return
    print("\nType `hint`, `reveal` or `skip` at any point.")
    answers, i = [], 0
    n = len(e["items"]) or 1
    while i < n:
        s = input(f"Answer {i + 1}: ").strip()
        if s == "hint":
            print(a.hint(e["id"]))
        elif s == "reveal":
            print(a.reveal(e["id"])["text"]); return
        elif s == "skip":
            show_result(a.submit(e["id"], "skip")); return
        elif not e["items"] or s in e["items"][i]["options"] or s == "unsure":
            answers.append(s); i += 1
        else:
            print("  Not one of the options.")
    why = input("Your reasoning in a sentence (optional): ").strip()
    conf = input("Confidence 0-100 (optional): ").strip()
    show_result(a.submit(e["id"], answers if e["items"] else answers[0], int(conf) if conf.isdigit() else None, why))


def build() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="uda", description="Find the consequential decisions nobody can yet vouch for, and close the gap with small executed experiments.")
    p.add_argument("--version", action="version", version=__version__)
    p.add_argument("--project", "-p", help="saved audit to use (default: the most recent)")
    s = p.add_subparsers(dest="cmd", required=True)

    def cmd(name, help_, *args):
        c = s.add_parser(name, help=help_)
        for names, kw in args:
            c.add_argument(*names, **kw)
        return c
    A_ = lambda *n, **k: (n, k)
    cmd("audit", "analyse a repository, file or patch", A_("path"), A_("--name"), A_("--python", default=sys.executable, help="interpreter that can run the project's tests"),
        A_("--budget", type=int, default=40, help="how many decisions to measure"), A_("--no-exec", action="store_true", help="static analysis only"),
        A_("--allow-weak-isolation", action="store_true", help="run code without namespaces; only for projects you trust"),
        A_("--patch", type=Path, help="audit only what this unified diff adds"), A_("--with-tests", type=Path, help="use this pytest file instead of the project's tests"),
        A_("--pack", type=Path, action="append", default=[], help="add hand-written replications (TOML)"),
        A_("--test-arg", action="append", default=[], help="extra pytest argument, e.g. a test path"))
    cmd("queue", "what to look at first", A_("-n", type=int, default=10))
    cmd("show", "one decision in detail", A_("ref"))
    cmd("session", "plan a session of 5, 10, 20 or 45 minutes", A_("minutes", type=int, choices=[5, 10, 20, 45]))
    cmd("experiments", "list experiments", A_("--type"))
    cmd("do", "attempt an experiment", A_("id"), A_("--answer", help="comma-separated option keys, file:line, none, unsure, skip or equivalent"),
        A_("--file", type=Path, help="a pytest file"), A_("--dir", type=Path, help="a repaired copy"), A_("--confidence", type=int), A_("--reason", default=""))
    cmd("hint", "show the next hint", A_("id"))
    cmd("reveal", "show the answer (records no evidence)", A_("id"))
    cmd("workspace", "create the broken copy for blind debugging", A_("id"))
    cmd("explain", "record your own explanation of a decision", A_("ref"), A_("--text", required=True), A_("--affects", required=True, help="a public function that depends on it"),
        A_("--falsifier", required=True, help="what observation would change your mind"))
    cmd("note", "add to the research notebook", A_("text"), A_("--question", action="store_true"), A_("--decision"))
    cmd("notebook", "print the research notebook")
    cmd("evidence", "what has been demonstrated, and what is due for a re-test")
    cmd("graph", "print the decision graph as Mermaid")
    cmd("report", "write the audit as HTML or Markdown", A_("--out", type=Path, required=True))
    cmd("question", "one question about the audited change, as Markdown for a pull request", A_("--out", type=Path), A_("--limit", type=int, default=4, help="how many edits to show, 1 to 4"))
    cmd("ask", "one question about your latest change", A_("repository", nargs="?", default="."),
        A_("--since", metavar="REV", help="compare with this revision (default: uncommitted work, otherwise the last commit)"),
        A_("--python", default=sys.executable, help="interpreter that can run the project's tests"), A_("--allow-weak-isolation", action="store_true"))
    cmd("mcp", "offer questions to an AI assistant (Model Context Protocol over stdio)", A_("--python", default=sys.executable, help="interpreter that can run the projects' tests"),
        A_("--allow-weak-isolation", action="store_true"))
    cmd("serve", "open the local interface", A_("--port", type=int, default=8765))
    cmd("challenge", "optional: ask a model for questions about a decision", A_("ref"), A_("--llm-url", required=True), A_("--llm-model", required=True), A_("--allow-remote-llm", action="store_true"))
    cmd("doctor", "check what the sandbox really blocks", A_("--allow-weak-isolation", action="store_true"))
    cmd("explain-model", "print the scoring and evidence rules")
    return p


def main(argv: list[str] | None = None) -> int:
    args = build().parse_args(argv)
    try:
        return run(args) or 0
    except BrokenPipeError:
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        return 0
    except (KeyboardInterrupt, EOFError):
        print("\nStopped. Nothing was recorded for this attempt.", file=sys.stderr)
        return 130
    except (FileNotFoundError, KeyError, ValueError, PermissionError, sandbox.IsolationUnavailable, RuntimeError, OSError) as e:
        print(f"uda: {e.args[0] if isinstance(e, KeyError) and e.args else e}", file=sys.stderr)
        return 2


def run(args) -> int | None:
    c = args.cmd
    if c == "doctor":
        r = sandbox.self_test(allow_weak=args.allow_weak_isolation)
        for k, v in r.items():
            print(f"{k:24} {v}")
        bad = [k for k, v in r.items() if v == "ALLOWED" and k != "write inside copy"]
        print("\nEverything outside the copy is blocked." if not bad else f"\nNot isolated: {', '.join(bad)}.")
        return 1 if bad else 0
    if c == "explain-model":
        print(score.__doc__, "\nWeights:", json.dumps(score.WEIGHTS, indent=1))
        for k, v in score.FACTOR_MEANING.items():
            print(f"  {k}: {v}")
        print("\nVerification gap:", score.VERIFICATION_GAP, "\nRationale gap:", score.RATIONALE_GAP, "\n\nConsequence priors:")
        for k, (w, why) in extract.FAMILIES.items():
            print(f"  {w:.2f} {k}: {why}")
        print("\n" + evidence.__doc__, "\nEvidence strength by exercise:", evidence.STRENGTH)
        return None
    if c == "audit":
        tty = sys.stderr.isatty()
        prog = (lambda i, n, t: print(f"\r  testing change {i}/{n}  {t[:60]:<60}", end="", file=sys.stderr)) if tty else (lambda *_: None)
        au = A.run_audit(args.path, name=args.name, python=os.path.abspath(args.python), budget=args.budget, execute=not args.no_exec, allow_weak=args.allow_weak_isolation,
                         patch=args.patch, supplied_tests=args.with_tests, packs=args.pack, test_args=tuple(args.test_arg), progress=prog)
        if tty:
            print(file=sys.stderr)
        k, b = au["counts"], au["baseline"]
        print(f"{au['project']}: {k['decisions']} decisions, {k['claims']} claims, {k['measured']} decisions tested by changing them, in {au['seconds']} s")
        print(f"Baseline: {b['passed']} tests pass ({b['isolation']} isolation)" if b["ok"] else f"Baseline: not available. {b['reason']}")
        if b.get("note"):
            print(b["note"])
        if au["unrecognised_changes"]:
            print("The patch also changes code in which UDA recognised no decision. Read these yourself:")
            for x in au["unrecognised_changes"]:
                print(f"  {x}")
        if e := au["evolution"]:
            print(f"Since the last audit: {len(e['added'])} added, {len(e['removed'])} removed, {len(e['code_changed'])} changed")
        print()
        store = Store()
        show_queue(Assessor(au, store), 5)
        print("\nNext: `uda session 10`, `uda serve`, or `uda report --out audit.html`")
        return None
    if c == "mcp":
        from .mcp_server import serve
        return serve(Store(), os.path.abspath(args.python), args.allow_weak_isolation)
    if c == "ask":
        from .ask import question_for_change, why_none
        print("Testing the change in a sandbox…", file=sys.stderr)
        a, e = question_for_change(args.repository, args.since, Store(), python=os.path.abspath(args.python), allow_weak=args.allow_weak_isolation)
        if a is None:
            print("Nothing has changed since that revision.")
            return None
        if e:
            ask(a, e)
        else:
            print(why_none(a))
        if unread := a.audit["unrecognised_changes"]:
            print("\nUDA could not read these changed functions. Look at them yourself:\n  " + "\n  ".join(unread))
        return None
    name = args.project or last_project()
    store = Store()
    a = Assessor(A.load(name), store)
    if c == "queue":
        show_queue(a, args.n)
    elif c == "show":
        d = a.decision(args.ref)
        cov = store.coverage(name, d)
        print(f"{d.title}\n{d.loc} in {d.loc.symbol}\n\n{textwrap.indent(d.snippet, '    ')}\n\nWhy it matters: {d.why}\nTests: {d.verification.get('detail')}")
        print("Artifact risk factors: " + ", ".join(f"{k} {v}" for k, v in d.risk["factors"].items()) + f" -> {d.risk['band']}")
        for r in d.rationale:
            print(f"{'Reason' if r.gives_reason else 'Mention'}: {r.file}:{r.line} {r.text[:160]}")
        for x in d.contradictions:
            print(f"Contradiction: {x}")
        print("Your evidence" + (" (provisional: none recorded)" if cov["provisional"] else "") + ": " + ", ".join(f"{k} {v['state']}" for k, v in cov["dimensions"].items()))
        for e in a.audit["experiments"]:
            if e["decision_id"] == d.id:
                print(f"  uda do {e['id']}   {e['type']}, about {e['minutes']} min")
    elif c == "session":
        plan = a.plan(args.minutes)
        if not plan:
            print("Nothing fits that length, or everything that fits is already demonstrated.")
        for i, x in enumerate(plan, 1):
            e = x["exp"]
            print(f"{i}. {e['title']}  (about {e['minutes']} min)\n   uda do {e['id']}\n   Why now: {'; '.join(x['why'])}\n   Outcome: {e['completion']}")
    elif c == "experiments":
        for e in a.audit["experiments"]:
            if not args.type or e["type"] == args.type:
                print(f"{e['id']}  {e['type']:18} {e['minutes']:>2} min  {e['title']}")
    elif c == "do":
        e = a.exp(args.id)
        if args.file:
            ans = args.file.read_text(encoding="utf-8")
        elif args.dir:
            ans = {"dir": str(args.dir)}
        elif args.answer is not None:
            ans = args.answer
            if e["items"] and ans not in ("skip", "unsure"):
                ans = [x.strip() for x in ans.split(",")]
        else:
            ask(a, e)
            return None
        show_result(a.submit(e["id"], ans, args.confidence, args.reason))
    elif c == "hint":
        print(a.hint(args.id))
    elif c == "reveal":
        print(a.reveal(args.id)["text"])
    elif c == "workspace":
        print(a.workspace(args.id))
    elif c == "explain":
        r = a.explain(args.ref, args.text, args.affects, args.falsifier)
        print(f"{r['outcome'].capitalize()}. {r['feedback']}")
    elif c == "note":
        store.note(name, args.text, "question" if args.question else "note", a.decision(args.decision).id if args.decision else None)
        print("Saved.")
    elif c == "notebook":
        for n in store.notes(name):
            print(f"{report.when(n['ts'])}  [{n['kind']}] {n['text']}")
    elif c == "evidence":
        rows = [r for r in a.queue() if not r["provisional"]]
        if not rows:
            print("No evidence recorded yet, so UDA makes no statement about what you understand.")
        for r in rows:
            print(f"{r['decision'].title}")
            for k, v in r["dimensions"].items():
                print(f"    {k:14} {v['state']}")
        for (did, dim), over in store.due(name).items():
            if did in a.decisions:
                print(f"Due for a re-test ({over} days overdue): {a.decisions[did].title}, {dim}")
        if cal := store.calibration():
            print(f"Across {cal['n']} unaided answers, mean confidence was {cal['mean_confidence']}% and {cal['accuracy']}% were right.")
    elif c == "graph":
        print(graph.mermaid(a.audit["graph"]))
    elif c == "report":
        args.out.write_text(report.html(a) if args.out.suffix == ".html" else report.markdown(a), encoding="utf-8")
        print(f"Wrote {args.out}")
    elif c == "question":
        from .question import markdown
        text = markdown(a, args.limit)
        if args.out:
            args.out.write_text(text, encoding="utf-8")
            print(f"Wrote {args.out}")
        else:
            print(text)
    elif c == "serve":
        from .server import make
        srv, _ = make(name, args.port)
        print(f"UDA is at http://127.0.0.1:{srv.server_port}  (only reachable from this computer; Ctrl+C stops it)", flush=True)
        try:
            srv.serve_forever()
        finally:
            srv.server_close()
    elif c == "challenge":
        print("Suggested by a model. Unverified, and never counted as evidence.\n")
        print(llm.challenge(a.decision(args.ref), llm.ChatEndpoint(args.llm_url, args.llm_model, args.allow_remote_llm)))
    return None
