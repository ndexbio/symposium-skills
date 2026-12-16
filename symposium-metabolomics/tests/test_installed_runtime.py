"""The skill as a user installs it: from the built zip, on a Python with no packages of its own.

    python3 -I tests/test_installed_runtime.py <zip>

It extracts the zip into a temporary skills folder and, with a temporary home folder:

  1. runs the extracted skill's scripts/runtime.py, which builds the skill's environment from the
     requirements.lock.txt the zip holds (this needs PyPI; pip's cache makes later runs quick);
  2. runs a probe through the extracted scripts/run_limited.py, which imports every library the
     analysis uses and reads each locked package's installed version;
  3. runs `qcrsc.py selftest` through the same guard.

It checks the probe ran on <home>/.symposium-metabolomics/runtime's Python, that every installed
version is the one the lock pins, and that the self-test passes. Standard library only; run it with
the host's Python 3.12 or later, not the repository's .venv. Exits 0 when every check passes.
"""

import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import zipfile

SKILL = "symposium-metabolomics"

PROBE = r"""
import json, sys
from importlib import metadata
import numpy, pandas, scipy, matplotlib, statsmodels, sklearn, openpyxl, networkx, reportlab, pypdf
lock = [l.split("==") for l in open(sys.argv[1], encoding="utf-8").read().split() if "==" in l]
print(json.dumps({"python": sys.executable,
                  "versions": {name: metadata.version(name) for name, _ in lock}}))
"""


def main(argv):
    if len(argv) != 1:
        print(__doc__.strip(), file=sys.stderr)
        return 2
    zpath = pathlib.Path(argv[0]).resolve()
    top = pathlib.Path(tempfile.mkdtemp(prefix="installed-runtime-"))
    checks = []

    def check(label, ok, detail=""):
        checks.append(ok)
        print(f"  [{'ok ' if ok else 'FAIL'}] {label}", flush=True)
        if not ok:
            print(f"         {detail}", flush=True)

    try:
        skills, home, run = top / "skills", top / "home", top / "run"
        for d in (skills, home, run):
            d.mkdir()
        with zipfile.ZipFile(zpath) as z:
            z.extractall(skills)
        skill = skills / SKILL
        lock = skill / "requirements.lock.txt"
        check("the zip holds requirements.lock.txt and scripts/runtime.py",
              lock.is_file() and (skill / "scripts" / "runtime.py").is_file(), str(skill))
        env = dict(os.environ, HOME=str(home), USERPROFILE=str(home))
        guard = [sys.executable, "-I", str(skill / "scripts" / "run_limited.py")]

        p = subprocess.run([sys.executable, "-I", str(skill / "scripts" / "runtime.py")], env=env,
                           capture_output=True, text=True, timeout=1800)
        out = json.loads(p.stdout) if p.stdout.strip().startswith("{") else {}
        runtime_dir = os.path.realpath(home / ".symposium-metabolomics" / "runtime")
        check("runtime.py builds the environment from the zip's lock",
              p.returncode == 0 and "python" in out, f"rc {p.returncode}: {p.stdout} {p.stderr[-500:]}")

        (run / "probe.py").write_text(PROBE)
        p = subprocess.run(guard + ["probe.py", str(lock)], cwd=run, env=env,
                           capture_output=True, text=True, timeout=600)
        probe = json.loads(p.stdout.strip().splitlines()[-1]) if p.returncode == 0 and p.stdout.strip() else {}
        exe = probe.get("python", "")
        on_runtime = bool(exe) and os.path.realpath(os.path.dirname(os.path.dirname(exe))) == runtime_dir
        check("the probe runs through the guard on the environment's Python, and imports every library",
              p.returncode == 0 and on_runtime, f"rc {p.returncode}: python {exe}; {p.stderr[-800:]}")

        pinned = dict(line.split("==") for line in lock.read_text(encoding="utf-8").split() if "==" in line)
        got = probe.get("versions", {})
        off = {k: (v, got.get(k)) for k, v in pinned.items() if got.get(k) != v}
        check(f"every installed version is the one the lock pins ({len(pinned)} packages)",
              bool(pinned) and not off, off)

        p = subprocess.run(guard + [str(skill / "scripts" / "qcrsc.py"), "selftest"], cwd=run, env=env,
                           capture_output=True, text=True, timeout=600)
        check("qcrsc.py selftest passes through the guard", p.returncode == 0,
              f"rc {p.returncode}: {p.stdout[-500:]} {p.stderr[-500:]}")
    finally:
        shutil.rmtree(top, ignore_errors=True)

    print(f"\n  installed runtime ({sys.platform}): {sum(checks)}/{len(checks)}")
    return 0 if all(checks) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
