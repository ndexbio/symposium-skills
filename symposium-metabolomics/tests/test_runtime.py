"""Tests of scripts/runtime.py, the skill's own Python environment, on macOS, Linux and Windows.

    python3 -I tests/test_runtime.py

Each case works in a temporary skill folder whose requirements.lock.txt lists no packages, and a
temporary home folder, so no case needs the network or touches the real home. Standard library
only; needs Python 3.12 or later, as the runtime does; exits 0 when every case passes.
"""

import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

TESTS = pathlib.Path(__file__).resolve().parent
SCRIPTS = TESTS.parent / "scripts"
sys.path.insert(0, str(SCRIPTS))
import runtime  # noqa: E402


def place():
    """A temporary skill folder with an empty lock, and a home folder; returns (top, skill, home)."""
    top = pathlib.Path(tempfile.mkdtemp(prefix="runtime-"))
    skill, home = top / "skill", top / "home"
    (skill / "scripts").mkdir(parents=True)
    home.mkdir()
    (skill / "requirements.lock.txt").write_text("")
    return top, skill, home


def counted(fn):
    """Run fn with runtime._build counted; returns (result, builds)."""
    builds, real = [], runtime._build

    def build(*a, **k):
        builds.append(1)
        return real(*a, **k)

    runtime._build = build
    try:
        return fn(), len(builds)
    finally:
        runtime._build = real


def ended_pid():
    p = subprocess.Popen([sys.executable, "-c", "pass"])
    p.wait()
    return p.pid


# ------------------------------------------------------------------ cases


def case_first_use_builds_and_stamps():
    top, skill, home = place()
    py, builds = counted(lambda: runtime.ensure(skill, home))
    env = home / ".symposium-metabolomics" / "runtime"
    stamp = env / runtime.STAMP
    ok = (builds == 1 and pathlib.Path(py).exists() and py == runtime.python_in(env)
          and stamp.read_text().strip() == runtime._digest(skill / "requirements.lock.txt"))
    shutil.rmtree(top)
    return ok, {"python": str(py), "builds": builds}


def case_second_use_reuses():
    top, skill, home = place()
    runtime.ensure(skill, home)
    stamp = home / ".symposium-metabolomics" / "runtime" / runtime.STAMP
    before = stamp.stat().st_mtime_ns
    _, builds = counted(lambda: runtime.ensure(skill, home))
    ok = builds == 0 and stamp.stat().st_mtime_ns == before
    shutil.rmtree(top)
    return ok, {"builds": builds}


def case_changed_lock_rebuilds():
    top, skill, home = place()
    runtime.ensure(skill, home)
    (skill / "requirements.lock.txt").write_text("# pinned again\n")
    _, builds = counted(lambda: runtime.ensure(skill, home))
    stamp = home / ".symposium-metabolomics" / "runtime" / runtime.STAMP
    ok = builds == 1 and stamp.read_text().strip() == runtime._digest(skill / "requirements.lock.txt")
    shutil.rmtree(top)
    return ok, {"builds": builds}


CONCURRENT = """
import pathlib, sys
sys.path.insert(0, sys.argv[1])
import runtime
real = runtime._build
def build(*a, **k):
    with open(sys.argv[4], "a") as f:
        f.write("built\\n")
    return real(*a, **k)
runtime._build = build
print(runtime.ensure(pathlib.Path(sys.argv[2]), pathlib.Path(sys.argv[3])))
"""


def case_concurrent_uses_build_once():
    top, skill, home = place()
    log = top / "builds.log"
    cmd = [sys.executable, "-I", "-c", CONCURRENT, str(SCRIPTS), str(skill), str(home), str(log)]
    procs = [subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) for _ in range(2)]
    outs = [p.communicate(timeout=300) for p in procs]
    paths = {o[0].strip() for o in outs}
    builds = log.read_text().count("built") if log.exists() else 0
    base = home / ".symposium-metabolomics"
    ok = (all(p.returncode == 0 for p in procs) and len(paths) == 1 and builds == 1
          and not list(base.glob("runtime.build-*")) and not (base / "runtime.lock").exists())
    shutil.rmtree(top)
    return ok, {"paths": sorted(paths), "builds": builds, "stderr": [o[1][-300:] for o in outs]}


def case_ended_builders_lock_is_taken_over():
    top, skill, home = place()
    base = home / ".symposium-metabolomics"
    base.mkdir(parents=True)
    (base / "runtime.lock").write_text(json.dumps({"pid": ended_pid(), "started": "2026-01-01T00:00:00Z"}))
    py = runtime.ensure(skill, home)
    ok = pathlib.Path(py).exists() and not (base / "runtime.lock").exists()
    shutil.rmtree(top)
    return ok, {"python": str(py)}


def case_ended_builders_directory_is_removed():
    top, skill, home = place()
    base = home / ".symposium-metabolomics"
    left = base / f"runtime.build-{ended_pid()}"
    (left / "half").mkdir(parents=True)
    runtime.ensure(skill, home)
    ok = not left.exists() and (base / "runtime").is_dir()
    shutil.rmtree(top)
    return ok, {"left behind": left.exists()}


def case_python_below_312_is_refused():
    top, skill, home = place()
    try:
        runtime.ensure(skill, home, version=(3, 11, 9))
        ok, detail = False, "built"
    except runtime.RuntimeUnavailable as e:
        ok = "3.11.9" in e.report["error"] and "3.12 or later" in e.report["needs"]
        detail = e.report
    ok = ok and not (home / ".symposium-metabolomics" / "runtime").exists()
    shutil.rmtree(top)
    return ok, detail


def case_failed_build_reports_and_leaves_nothing():
    top, skill, home = place()
    base = home / ".symposium-metabolomics"
    try:
        runtime.ensure(skill, home, python=str(top / "no-such-python"))
        ok, detail = False, "built"
    except runtime.RuntimeUnavailable as e:
        ok = e.report["error"].startswith("the skill could not") and "needs" in e.report
        detail = e.report
    except OSError as e:
        ok, detail = False, repr(e)
    ok = (ok and not (base / "runtime").exists() and not list(base.glob("runtime.build-*"))
          and not (base / "runtime.lock").exists())
    shutil.rmtree(top)
    return ok, detail


def case_python_path_follows_the_platform():
    env = pathlib.Path("env")
    want = env / "Scripts" / "python.exe" if os.name == "nt" else env / "bin" / "python"
    return runtime.python_in(env) == want, str(runtime.python_in(env))


def case_command_prints_the_python():
    top, skill, home = place()
    shutil.copy(SCRIPTS / "runtime.py", skill / "scripts" / "runtime.py")
    env = dict(os.environ, HOME=str(home), USERPROFILE=str(home))
    p = subprocess.run([sys.executable, "-I", str(skill / "scripts" / "runtime.py")], env=env,
                       capture_output=True, text=True, timeout=300)
    try:
        out = json.loads(p.stdout)
    except ValueError:
        out = {}
    want = runtime.python_in(home / ".symposium-metabolomics" / "runtime")
    ok = p.returncode == 0 and pathlib.Path(out.get("python", "")) == want
    shutil.rmtree(top)
    return ok, {"rc": p.returncode, "stdout": p.stdout, "stderr": p.stderr[-300:]}


CASES = [
    ("the first use builds the environment and writes the stamp", case_first_use_builds_and_stamps),
    ("a second use reuses the environment unchanged", case_second_use_reuses),
    ("a changed lock rebuilds the environment", case_changed_lock_rebuilds),
    ("two uses at once build one environment", case_concurrent_uses_build_once),
    ("a build lock left by an ended process is taken over", case_ended_builders_lock_is_taken_over),
    ("a build directory left by an ended process is removed", case_ended_builders_directory_is_removed),
    ("a Python below 3.12 gets the version report", case_python_below_312_is_refused),
    ("a failed build gives the error report and leaves no environment", case_failed_build_reports_and_leaves_nothing),
    ("the environment's Python path follows the platform", case_python_path_follows_the_platform),
    ("the command prints the environment's Python as JSON", case_command_prints_the_python),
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
    print(f"\n  runtime ({sys.platform}): {len(CASES) - bad}/{len(CASES)}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
