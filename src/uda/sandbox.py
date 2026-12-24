"""Run project code on a disposable copy, isolated from the rest of the machine.

Levels, reported with every result:
  namespace     Linux user+mount+pid+network namespaces: no network, the file
                system is read-only except the copy, home directories are hidden.
  process-only  A subprocess with a clean environment and resource limits. This
                is NOT a security boundary. It must be requested explicitly.
"""
from __future__ import annotations

import functools
import os
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

from .ingest import SECRET_FILES, SKIP_DIRS

# $1 = writable dir, $2.. = command. HIDE holds newline-separated directories.
_NS_SCRIPT = r"""
set -e
W="$1"; shift
mount --bind "$W" "$W"
while read -r _ mp _ opts _; do
  mp=$(printf '%b' "$mp")
  case "$mp" in "$W"|/proc|/proc/*) continue;; esac
  mount -o remount,bind,ro "$mp" 2>/dev/null || mount --bind -o ro "$mp" "$mp" 2>/dev/null || true
done < /proc/self/mounts
printf '%s\n' "$HIDE" | while IFS= read -r d; do
  if [ -d "$d" ]; then mount -t tmpfs -o size=64k,ro none "$d" || exit 97; fi
done
unset HIDE
mount -t tmpfs -o size=256m none /dev/shm 2>/dev/null || true
cd "$W/work"
ulimit -t "$UDA_CPU"; ulimit -v 6291456; ulimit -f 262144; ulimit -c 0
exec "$@"
"""


class IsolationUnavailable(RuntimeError):
    pass


@dataclass
class Result:
    code: int
    out: str
    timed_out: bool
    isolation: str


def _hide(python: str) -> list[str]:
    """Directories to blank out, keeping the interpreter reachable."""
    home = Path.home().resolve()
    needed = {Path(python).resolve(), Path(python).absolute(), Path(sys.base_prefix).resolve()}
    private = [Path("/mnt/user-data")]
    if not any(p.is_relative_to(home) for p in needed) and home != Path("/"):
        private.append(home)
    else:
        private += [home / d for d in (".ssh", ".aws", ".gnupg", ".config", ".claude", ".kube", ".docker", ".azure", "Documents", "Desktop", "Downloads")]
    if home != Path("/root") and not any(p.is_relative_to("/root") for p in needed):
        private.append(Path("/root"))
    return [str(p) for p in private if p.is_dir() and os.access(p, os.X_OK)]


@functools.lru_cache(maxsize=4)
def available(python: str = sys.executable) -> bool:
    if sys.platform != "linux" or not shutil.which("unshare"):
        return False
    with workspace(None) as ws:
        r = _run_ns(ws, [python, "-c", "print('up')"], {}, 20)
        return r.code == 0 and "up" in r.out


class workspace:
    """A temporary directory holding `work/` (a copy of the project) and `tmp/`."""

    def __init__(self, src: str | Path | None):
        self.src = src

    def __enter__(self) -> Path:
        self.dir = Path(tempfile.mkdtemp(prefix="uda-")).resolve()
        if self.src:
            copy_project(self.src, self.dir / "work")
        else:
            (self.dir / "work").mkdir()
        (self.dir / "tmp").mkdir()
        return self.dir

    def __exit__(self, *exc):
        shutil.rmtree(self.dir, ignore_errors=True)


def copy_project(src: str | Path, dst: Path) -> None:
    def ignore(d, names):
        return [n for n in names if n in SKIP_DIRS - {"build", "vendor", "_vendor", "third_party"} or SECRET_FILES.search(n)]
    shutil.copytree(src, dst, ignore=ignore, symlinks=True)


def _env(ws: Path, extra: dict[str, str]) -> dict[str, str]:
    # Deliberately built from nothing: the caller's environment may hold secrets.
    work = ws / "work"
    env = {"PATH": "/usr/local/bin:/usr/bin:/bin", "HOME": str(ws / "tmp"), "TMPDIR": str(ws / "tmp"), "LANG": "C.UTF-8",
           "PYTHONHASHSEED": "0", "PYTHONDONTWRITEBYTECODE": "1", "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "MPLBACKEND": "Agg",
           "PYTHONPATH": os.pathsep.join([str(ws / "tmp" / "plugin"), str(work / "src"), str(work / "lib"), str(work)])}
    return {**env, **extra}


def _spawn(cmd: list[str], env: dict[str, str], cwd: Path, timeout: float, isolation: str, preexec=None) -> Result:
    p = subprocess.Popen(cmd, env=env, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                         start_new_session=True, preexec_fn=preexec)
    try:
        out, _ = p.communicate(timeout=timeout)
        timed = False
    except subprocess.TimeoutExpired:
        os.killpg(p.pid, signal.SIGKILL)
        out, _ = p.communicate()
        timed = True
    return Result(p.returncode, out.decode(errors="replace")[-200_000:], timed, isolation)


def _run_ns(ws: Path, cmd: list[str], extra: dict[str, str], timeout: float) -> Result:
    env = _env(ws, extra) | {"HIDE": "\n".join(_hide(cmd[0])), "UDA_CPU": str(int(timeout * 2) + 5)}
    full = ["unshare", "--user", "--map-root-user", "--net", "--ipc", "--mount", "--pid", "--fork", "--kill-child", "--mount-proc",
            "bash", "-c", _NS_SCRIPT, "uda", str(ws), *cmd]
    return _spawn(full, env, ws, timeout, "namespace")


def run(ws: Path, cmd: list[str], *, env: dict[str, str] | None = None, timeout: float = 60, allow_weak: bool = False) -> Result:
    if available(cmd[0]):
        return _run_ns(ws, cmd, env or {}, timeout)
    if not allow_weak:
        raise IsolationUnavailable(
            "Strong isolation (Linux namespaces) is not available here, so UDA will not run project code. "
            "Run inside a Linux container or VM, or pass --allow-weak-isolation if you already trust this project.")
    limits = f"ulimit -t {int(timeout * 2) + 5}; ulimit -c 0; exec {shlex.join(cmd)}"
    return _spawn(["bash", "-c", limits], _env(ws, env or {}), ws / "work", timeout, "process-only")


PROBE = r"""
import os, socket, sys
r = {}
def attempt(name, fn):
    try: fn(); r[name] = "ALLOWED"
    except Exception as e: r[name] = "blocked"
attempt("network", lambda: socket.create_connection(("1.1.1.1", 53), 2).close())
attempt("write outside copy", lambda: open(os.path.join(sys.argv[1], "uda_escape"), "w").close())
attempt("write /etc", lambda: open("/etc/uda_escape", "w").close())
def readhome():
    if not os.listdir(sys.argv[2]): raise OSError
attempt("read home directory", readhome)
open("ok.txt", "w").write("x"); r["write inside copy"] = "ALLOWED"
r["inherited environment"] = "ALLOWED" if "UDA_CANARY" in os.environ else "blocked"
print(__import__("json").dumps(r))
"""


def self_test(python: str = sys.executable, allow_weak: bool = False) -> dict[str, str]:
    import json
    os.environ["UDA_CANARY"] = "secret"
    try:
        with workspace(None) as ws:
            res = run(ws, [python, "-c", PROBE, tempfile.gettempdir(), str(Path.home())], timeout=20, allow_weak=allow_weak)
    finally:
        del os.environ["UDA_CANARY"]
        Path(tempfile.gettempdir(), "uda_escape").unlink(missing_ok=True)
    return {"isolation": res.isolation, **json.loads(res.out.strip().splitlines()[-1])}
