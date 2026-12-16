"""Tests of scripts/run_limited.py, the memory guard, on macOS, Linux and Windows.

    python3 -I tests/test_run_limited.py

Each case starts tests/guard_harness.py as a process of its own, with a stand-in script that only
sleeps, and the guard's readers replaced: a stop never reaches this process, and the machine's
memory is never filled. The one case on real memory takes about 230 MB for a few seconds.
Standard library only; exits 0 when every case passes.
"""

import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import textwrap
import time
import types

TESTS = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(TESTS.parent / "scripts"))
import run_limited  # noqa: E402

HARNESS = TESTS / "guard_harness.py"
MB = 2 ** 20

# Stand-in scripts. Each process, the stand-in and every worker, records its pid as a file of its
# own, <pid>.pid (appends from several processes to one file overwrite each other on Windows), and
# the stand-in creates `ready` once they are all running, so a replaced reading trips only after that.
SLEEPER = """
import os, sys, time
open(f"{os.getpid()}.pid", "w").close()
open("ready", "w").close()
time.sleep(60)
"""

POOL = """
import glob, os, time
from multiprocessing import Pool

def work(_):
    open(f"{os.getpid()}.pid", "w").close()
    time.sleep(60)

if __name__ == "__main__":
    open(f"{os.getpid()}.pid", "w").close()
    with Pool(2) as p:
        r = p.map_async(work, range(2), chunksize=1)
        while len(glob.glob("*.pid")) < 3:
            time.sleep(0.1)
        open("ready", "w").close()
        r.get()
"""

ALLOC = """
import os, time
from multiprocessing import Pool

def work(_):
    open(f"{os.getpid()}.pid", "w").close()
    b = bytearray(64 * 2 ** 20)
    for i in range(0, len(b), 4096):
        b[i] = 1
    time.sleep(60)

if __name__ == "__main__":
    open(f"{os.getpid()}.pid", "w").close()
    with Pool(2) as p:
        p.map(work, range(2), chunksize=1)
"""

EXIT = """
import sys
sys.exit(int(sys.argv[1]))
"""

MARK = """
open("ran", "w").close()
"""

WHICH = """
import sys
open("python.txt", "w").write(sys.executable)
"""


# ------------------------------------------------------------------ helpers


def alive(pid):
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


def survivors(folder, wait=5):
    """The pids the stand-in recorded that are still running, after up to `wait` seconds."""
    pids = [int(f.stem) for f in folder.glob("*.pid")]
    deadline = time.time() + wait
    while True:
        left = [p for p in pids if alive(p)]
        if not left or time.time() > deadline:
            return pids, left
        time.sleep(0.2)


def guard(spec, body, *args, when_ready=False):
    """Run a stand-in under the guard through the harness, in a new folder.

    With when_ready, the replaced free-memory and size readings take effect only once the stand-in
    has created `ready`; before that they read a safe 50% and 0 bytes."""
    folder = pathlib.Path(tempfile.mkdtemp(prefix="guard-"))
    script = folder / "standin.py"
    script.write_text(textwrap.dedent(body))
    if when_ready:
        spec = dict(spec, when=str(folder / "ready"))
    t0 = time.time()
    p = subprocess.run([sys.executable, "-I", str(HARNESS), json.dumps(spec), str(script), *args],
                       cwd=folder, capture_output=True, text=True, timeout=90)
    return types.SimpleNamespace(rc=p.returncode, err=p.stderr, folder=folder, ended=time.time(), started=t0,
                                 records=sorted(folder.glob("memory_guard_*.json")))


def record(r):
    return json.loads(r.records[0].read_text()) if r.records else {}


def stopped(r, condition):
    rec = record(r)
    pids, left = survivors(r.folder)
    ok = (r.rc == run_limited.EXIT_MEMORY_GUARD and len(r.records) == 1 and rec.get("condition") == condition
          and "MEMORY GUARD: stopped" in r.err and pids and not left)
    return ok, pids, left, rec


# ------------------------------------------------------------------ cases


def case_stop_on_free_memory():
    r = guard({"free_percent": 5}, SLEEPER, when_ready=True)
    ok, pids, left, rec = stopped(r, "machine_free_memory")
    took = r.ended - (r.folder / "ready").stat().st_mtime if (r.folder / "ready").exists() else None
    ok = ok and took is not None and took <= 2 * run_limited.POLL_SECONDS + 1.5
    return ok, {"rc": r.rc, "record": rec, "pids": pids, "alive": left, "seconds after ready": took, "stderr": r.err}


def case_stop_on_script_size():
    r = guard({"size_bytes": 10 ** 15}, SLEEPER, when_ready=True)
    ok, pids, left, rec = stopped(r, "script_size")
    return ok, {"rc": r.rc, "record": rec, "pids": pids, "alive": left, "stderr": r.err}


def case_stop_leaves_no_worker():
    r = guard({"free_percent": 5}, POOL, when_ready=True)
    ok, pids, left, rec = stopped(r, "machine_free_memory")
    ok = ok and len(pids) == 3
    return ok, {"rc": r.rc, "pids": pids, "alive": left, "stderr": r.err}


def case_no_stop_passes_the_exit_code():
    out = {}
    for code in (0, 7):
        r = guard({}, EXIT, str(code))
        out[code] = (r.rc, len(r.records), r.err)
    ok = out[0][:2] == (0, 0) and out[7][:2] == (7, 0)
    return ok, out


def case_refusal():
    out = {}
    for label, spec in (("unsupported platform", {"unsupported": True}), ("unreadable memory", {"free_percent": None})):
        r = guard(spec, MARK)
        out[label] = (r.rc, (r.folder / "ran").exists(), r.err.strip())
    ok = all(rc == run_limited.EXIT_MEMORY_GUARD and not ran and err.startswith("MEMORY GUARD: cannot read")
             for rc, ran, err in out.values())
    return ok, out


def case_runtime_refusal():
    r = guard({"runtime_fail": True}, MARK)
    ok = (r.rc == run_limited.EXIT_MEMORY_GUARD and not (r.folder / "ran").exists()
          and r.err.strip().startswith("MEMORY GUARD: cannot prepare the Python environment:")
          and '"needs"' in r.err)
    return ok, {"rc": r.rc, "ran": (r.folder / "ran").exists(), "stderr": r.err.strip()}


def case_script_runs_on_the_runtime_python():
    """The guard itself, not the harness: in a skill folder whose lock lists no packages, with a
    home folder of its own, the script runs on the Python of <home>/.symposium-metabolomics/runtime."""
    top = pathlib.Path(tempfile.mkdtemp(prefix="guard-runtime-"))
    skill, home, folder = top / "skill", top / "home", top / "run"
    (skill / "scripts").mkdir(parents=True)
    home.mkdir()
    folder.mkdir()
    for name in ("run_limited.py", "runtime.py"):
        (skill / "scripts" / name).write_bytes((TESTS.parent / "scripts" / name).read_bytes())
    (skill / "requirements.lock.txt").write_text("")
    (folder / "which.py").write_text(textwrap.dedent(WHICH))
    env = dict(os.environ, HOME=str(home), USERPROFILE=str(home))
    p = subprocess.run([sys.executable, "-I", str(skill / "scripts" / "run_limited.py"), "which.py"],
                       cwd=folder, env=env, capture_output=True, text=True, timeout=300)
    exe = (folder / "python.txt").read_text() if (folder / "python.txt").exists() else ""
    want = os.path.realpath(home / ".symposium-metabolomics" / "runtime")
    got = os.path.realpath(os.path.dirname(os.path.dirname(exe))) if exe else ""
    ok = p.returncode == 0 and got == want
    detail = {"rc": p.returncode, "python": exe, "want under": want, "stderr": p.stderr.strip()}
    shutil.rmtree(top, ignore_errors=True)
    return ok, detail


def case_parsers():
    g = run_limited
    meminfo = "MemTotal:       16000000 kB\nMemFree:          500000 kB\nMemAvailable:    1600000 kB\n"
    status = types.SimpleNamespace(ullTotalPhys=32 * 2 ** 30, dwMemoryLoad=93)
    got = {
        "sysctl level": g.parse_sysctl("86\n"),
        "sysctl memsize": g.parse_sysctl("25769803776\n"),
        "meminfo": g.parse_meminfo(meminfo),
        "memory status": g.parse_memory_status(status),
    }
    ok = (got["sysctl level"] == 86 and got["sysctl memsize"] == 25769803776
          and got["meminfo"] == (16000000 * 1024, 10.0) and got["memory status"] == (32 * 2 ** 30, 7.0))
    return ok, got


def case_real_size_reading():
    limit = 96 * MB
    r = guard({"free_percent": 50, "limit_bytes": limit}, ALLOC)
    ok, pids, left, rec = stopped(r, "script_size")
    ok = ok and rec.get("script_gb", 0) * run_limited.GB >= limit * 0.99
    return ok, {"rc": r.rc, "record": rec, "pids": pids, "alive": left, "stderr": r.err}


CASES = [
    ("a free-memory reading of 5% stops the script within 2 checks, and nothing survives", case_stop_on_free_memory),
    ("a size reading over the limit stops the script, and nothing survives", case_stop_on_script_size),
    ("a stop leaves no worker of a multiprocessing pool alive", case_stop_leaves_no_worker),
    ("with no stop, the script's exit code passes through and no record is written", case_no_stop_passes_the_exit_code),
    ("where memory cannot be read, the script never runs", case_refusal),
    ("where the Python environment cannot be prepared, the script never runs", case_runtime_refusal),
    ("the script runs on the Python of the skill's own environment", case_script_runs_on_the_runtime_python),
    ("the parsers read sysctl, /proc/meminfo and GlobalMemoryStatusEx", case_parsers),
    ("the real size reading sums the script and its workers (about 230 MB, a few seconds)", case_real_size_reading),
]


def main():
    bad = 0
    for label, case in CASES:
        try:
            ok, detail = case()
        except Exception as e:  # a case that cannot run fails, with why
            ok, detail = False, repr(e)
        bad += not ok
        print(f"  [{'ok ' if ok else 'FAIL'}] {label}", flush=True)
        if not ok:
            print(f"         {detail}", flush=True)
    print(f"\n  memory guard ({sys.platform}): {len(CASES) - bad}/{len(CASES)}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
