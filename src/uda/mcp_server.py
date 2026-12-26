"""A small Model Context Protocol server: JSON-RPC over stdio, standard library only.

It lets an AI assistant put one question to its user after changing code. The assistant receives the question without the
answer; the answer leaves this process only after an attempt was recorded. That is a courtesy, not a barrier: an assistant
that can read files could open sealed_answers.json, or reply in the user's place.
"""
from __future__ import annotations

import contextlib
import io
import json
import sys

from . import __version__, audit as A
from .ask import question_for_change, why_none
from .assess import Assessor
from .evidence import Store

VERSIONS = ("2025-06-18", "2025-03-26", "2024-11-05")
RELAY = ("Show this question to the user word for word and wait for their reply. Do not answer it, hint at it, or run code to find the "
         "answer: the point is to learn whether the user understands the change without you.")
TEXT = {"type": "string"}


def _tool(name, description, required=(), **props):
    return {"name": name, "description": description, "inputSchema": {"type": "object", "properties": props, "required": list(required)}}


TOOLS = [
    _tool("uda_question", "After changing Python code in a Git repository, get one short question that checks whether the user understands the change. " + RELAY,
          ["repository"], repository={**TEXT, "description": "path of the Git repository"},
          since={**TEXT, "description": "revision to compare with; default: uncommitted work, otherwise the last commit"}),
    _tool("uda_answer", "Grade the user's own reply and return the explanation. Pass only what the user said, never your own answer.",
          ["project", "id", "answers"], project=TEXT, id=TEXT, answers={"type": "array", "items": TEXT, "description": "one option key per item, in order; `unsure` is always allowed"},
          confidence={"type": "integer", "minimum": 0, "maximum": 100, "description": "only if the user gave one"}),
    _tool("uda_hint", "Next hint, only if the user asks for one. It lowers the weight of the answer.", ["project", "id"], project=TEXT, id=TEXT),
    _tool("uda_evidence", "What the user has demonstrated in a project. Anything not listed is unknown, not known.", ["project"], project=TEXT),
]


def call(name: str, a: dict, store: Store, python: str, allow_weak: bool = False) -> str:
    from .cli import show_exp, show_result
    out = io.StringIO()
    with contextlib.redirect_stdout(out):         # stdout carries the protocol, so nothing else may write to it
        if name == "uda_question":
            s, e = question_for_change(a["repository"], a.get("since") or None, store, python=python, allow_weak=allow_weak)
            if s is None:
                return "Nothing has changed since that revision."
            unread = s.audit["unrecognised_changes"]
            tail = "\n\nUDA could not read these changed functions, so the user should look at them directly: " + ", ".join(unread[:8]) if unread else ""
            if e is None:
                return why_none(s) + tail
            print(f"{RELAY}\n\nproject: {s.project}\nid: {e['id']}\n")
            show_exp(s, e)
            print(tail)
        elif name in ("uda_answer", "uda_hint", "uda_evidence"):
            s = Assessor(A.load(a["project"]), store)
            if name == "uda_hint":
                print(s.hint(a["id"]))
            elif name == "uda_answer":
                show_result(s.submit(a["id"], a["answers"], a.get("confidence"), "(relayed by an assistant)"))
            else:
                rows = [r for r in s.queue() if not r["provisional"]]
                for r in rows:
                    print(r["decision"].title + ": " + ", ".join(f"{k} {v['state']}" for k, v in r["dimensions"].items()))
                if not rows:
                    print("No evidence recorded yet, so UDA makes no statement about what the user understands.")
        else:
            raise ValueError(f"unknown tool {name!r}")
    return out.getvalue().strip()


def handle(msg, store: Store, python: str, allow_weak: bool = False) -> dict | None:
    if not isinstance(msg, dict):
        return {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "invalid request"}}
    if "id" not in msg:
        return None                                # a notification
    method, p = msg.get("method"), msg.get("params") or {}
    if method == "initialize":
        want = p.get("protocolVersion")
        result = {"protocolVersion": want if want in VERSIONS else VERSIONS[0], "capabilities": {"tools": {}}, "serverInfo": {"name": "uda", "version": __version__}}
    elif method == "ping":
        result = {}
    elif method == "tools/list":
        result = {"tools": TOOLS}
    elif method == "tools/call":
        try:
            text, bad = call(p.get("name"), p.get("arguments") or {}, store, python, allow_weak), False
        except Exception as ex:                    # a failed call must not end the server
            text, bad = f"{type(ex).__name__}: {ex}", True
        result = {"content": [{"type": "text", "text": text}], "isError": bad}
    else:
        return {"jsonrpc": "2.0", "id": msg["id"], "error": {"code": -32601, "message": f"method not found: {method}"}}
    return {"jsonrpc": "2.0", "id": msg["id"], "result": result}


def serve(store: Store, python: str, allow_weak: bool = False) -> None:
    for line in sys.stdin:
        try:
            msg = json.loads(line)
        except ValueError:
            reply = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "parse error"}}
        else:
            reply = handle(msg, store, python, allow_weak)
        if reply is not None:
            print(json.dumps(reply), flush=True)
