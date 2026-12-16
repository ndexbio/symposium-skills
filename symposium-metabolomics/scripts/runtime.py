#!/usr/bin/env python3
"""The skill's own Python environment, built from requirements.lock.txt.

    python3 -I <skill>/scripts/runtime.py

The environment is `<home>/.symposium-metabolomics/runtime/`, a virtual environment built with the
Python running this module (`python -m venv`, then its pip installs the skill's
`requirements.lock.txt`). Every script the skill runs, and every Python command the agent runs, use
its Python, which `ensure()` returns:

  * the lock's sha256 is kept in a stamp file inside the environment, and the environment is built
    again whenever the lock's digest differs from it;
  * it is built in `runtime.build-<pid>` beside its final place, the stamp written last, and then
    renamed into place, under a build lock, `runtime.lock`, that records the builder's process ID
    and start time: commands that start at once build it once, and each uses a whole one;
  * a build lock whose process has ended is taken over, and the `runtime.build-*` directories of
    ended builders are removed before a new build.

Run as a command, it prepares the environment and prints one JSON object on stdout:
`{"python": "<path>"}`, or the error report, `{"error": ..., "needs": ...}`, with exit code 1.

Standard library only; runs on any Python 3, and builds the environment on Python 3.12 or later.
"""

import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

MIN_PYTHON = (3, 12)
EXCLUDED_PYTHON = ((3, 14, 1),)
STAMP = "symposium-metabolomics-lock.sha256"
LOCK_FILE = "requirements.lock.txt"
WAIT_SECONDS = 1800
NEEDS = (
    "Python 3.12 or later (not 3.14.1) with its venv module (on Debian and Ubuntu, the python3-venv "
    "package), and network access to PyPI the first time the skill is used on this machine"
)


class RuntimeUnavailable(Exception):
    """The environment could not be prepared: `report` says what failed and what is needed."""

    def __init__(self, what, detail):
        super().__init__(what)
        self.report = {"error": f"the skill could not {what}: {detail}", "needs": NEEDS}


def skill_folder():
    return Path(__file__).resolve().parent.parent


def runtime_home(home=None):
    return Path(home if home is not None else Path.home()) / ".symposium-metabolomics"


def python_in(env):
    return env / "Scripts" / "python.exe" if os.name == "nt" else env / "bin" / "python"


def _digest(lock):
    return hashlib.sha256(lock.read_bytes()).hexdigest()


def _current(env, digest):
    stamp = env / STAMP
    return python_in(env).exists() and stamp.exists() and stamp.read_text(encoding="ascii").strip() == digest


def _requirements(lock):
    return [line for line in lock.read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.lstrip().startswith("#")]


def alive(pid):
    """Whether process `pid` is running; on Windows read through OpenProcess, never os.kill."""
    if pid <= 0:
        return False
    if os.name == "nt":
        import ctypes
        k32 = ctypes.WinDLL("kernel32")
        k32.OpenProcess.restype = ctypes.c_void_p
        h = k32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return False
        try:
            code = ctypes.c_ulong()
            k32.GetExitCodeProcess(ctypes.c_void_p(h), ctypes.byref(code))
            return code.value == 259  # STILL_ACTIVE
        finally:
            k32.CloseHandle(ctypes.c_void_p(h))
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


def _holder(lock_path):
    try:
        return int(json.loads(lock_path.read_text(encoding="utf-8")).get("pid", 0))
    except (OSError, ValueError, AttributeError):
        return 0


def _acquire(lock_path, wait=WAIT_SECONDS):
    """Take the build lock, taking over one whose builder has ended; wait while a builder runs."""
    deadline = time.time() + wait
    while True:
        try:
            fd = os.open(str(lock_path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            pid = _holder(lock_path)
            if not alive(pid):
                # an ended builder's lock; a lock still being written reads pid 0, so it is given a moment
                try:
                    fresh = pid == 0 and time.time() - lock_path.stat().st_mtime < 2
                except FileNotFoundError:  # its builder has just released it
                    continue
                if fresh:
                    time.sleep(0.2)
                    continue
                try:
                    lock_path.unlink()
                except FileNotFoundError:
                    pass
                continue
            if time.time() > deadline:
                raise RuntimeUnavailable("prepare its Python environment",
                                         f"another build (process {pid}) still holds {lock_path}")
            time.sleep(0.5)
            continue
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump({"pid": os.getpid(), "started": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}, f)
        return


def _release(lock_path):
    if _holder(lock_path) == os.getpid():
        try:
            lock_path.unlink()
        except FileNotFoundError:
            pass


def _sweep(base):
    """Remove the build directories of builders that have ended."""
    for d in base.glob("runtime.build-*"):
        try:
            pid = int(d.name.rsplit("-", 1)[1])
        except ValueError:
            pid = 0
        if pid == os.getpid() or not alive(pid):
            shutil.rmtree(d, ignore_errors=True)


def _run(cmd, what):
    try:
        p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    except OSError as e:
        raise RuntimeUnavailable(what, f"{cmd[0]} could not be started: {e}") from e
    if p.returncode != 0:
        tail = "\n".join(p.stdout.strip().splitlines()[-15:])
        raise RuntimeUnavailable(what, f"{' '.join(map(str, cmd[:4]))} exited {p.returncode}: {tail}")


def _build(base, env, lock, digest, python):
    build = base / f"runtime.build-{os.getpid()}"
    shutil.rmtree(build, ignore_errors=True)
    try:
        reqs = _requirements(lock)
        venv = [python, "-m", "venv", str(build)] + ([] if reqs else ["--without-pip"])
        _run(venv, "create its Python environment")
        if reqs:
            _run([str(python_in(build)), "-m", "pip", "install", "-q", "--disable-pip-version-check",
                  "-r", str(lock)], "install its Python packages from requirements.lock.txt")
        (build / STAMP).write_text(digest + "\n", encoding="ascii")
        shutil.rmtree(env, ignore_errors=True)
        os.replace(build, env)
    except BaseException:
        shutil.rmtree(build, ignore_errors=True)
        raise


def ensure(skill=None, home=None, python=None, version=None):
    """The environment's Python, building the environment first where it is missing or stale."""
    skill = Path(skill) if skill is not None else skill_folder()
    python = python or sys.executable
    version = tuple(version or sys.version_info[:3])
    base = runtime_home(home)
    env = base / "runtime"
    lock = skill / LOCK_FILE
    if not lock.is_file():
        raise RuntimeUnavailable("prepare its Python environment", f"{lock} is missing")
    digest = _digest(lock)
    if _current(env, digest):
        return python_in(env)
    if version[:2] < MIN_PYTHON or version in EXCLUDED_PYTHON:
        raise RuntimeUnavailable("prepare its Python environment",
                                 f"this Python is {'.'.join(map(str, version))}")
    base.mkdir(parents=True, exist_ok=True)
    lock_path = base / "runtime.lock"
    _acquire(lock_path)
    try:
        if _current(env, digest):  # another builder finished while this one waited
            return python_in(env)
        _sweep(base)
        shutil.rmtree(env, ignore_errors=True)
        _build(base, env, lock, digest, python)
        return python_in(env)
    finally:
        _release(lock_path)


def main():
    try:
        print(json.dumps({"python": str(ensure())}))
        return 0
    except RuntimeUnavailable as e:
        print(json.dumps(e.report))
        return 1


if __name__ == "__main__":
    sys.exit(main())
