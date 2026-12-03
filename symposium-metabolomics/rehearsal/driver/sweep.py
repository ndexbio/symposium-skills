#!/usr/bin/env python3
"""Stop a session's processes, and anything a rehearsal left running.

    sweep.py [--pgid <id>] --match <text>[,<text>...]

Stops every process in process group --pgid, and every process whose command line contains one
of the --match texts (the skill's run folders, the QA folder): SIGTERM, then SIGKILL five seconds
later for any still running. That catches a script detached out of the session's group. It never
stops itself or the processes it runs under. Prints `stopped leftover process <pid>: <command>`
for each. macOS and Linux; standard library only. watch.py and held.py import sweep().
"""

import argparse
import contextlib
import os
import signal
import subprocess
import time

TERM_GRACE_SECONDS = 5


def _table():
    out = subprocess.run(["ps", "-A", "-o", "pid=,ppid=,pgid=,command="], capture_output=True, text=True).stdout
    rows = []
    for line in out.splitlines():
        parts = line.split(None, 3)
        if len(parts) >= 3 and all(p.isdigit() for p in parts[:3]):
            rows.append((int(parts[0]), int(parts[1]), int(parts[2]), parts[3] if len(parts) > 3 else ""))
    return rows


def _alive(pid):
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


def targets(pgid=None, matches=()):
    rows = _table()
    parent = {pid: ppid for pid, ppid, _, _ in rows}
    mine, p = set(), os.getpid()
    while p and p not in mine:  # this process and every process it runs under
        mine.add(p)
        p = parent.get(p, 0)
    found = []
    for pid, _, group, cmd in rows:
        if pid in mine:
            continue
        if (pgid and group == pgid) or any(m and m in cmd for m in matches):
            found.append((pid, cmd))
    return found


def sweep(pgid=None, matches=()):
    """Stop them; return [(pid, command)] of what was stopped."""
    found = targets(pgid, matches)
    for pid, _ in found:
        with contextlib.suppress(ProcessLookupError):  # it has already ended
            os.kill(pid, signal.SIGTERM)
    deadline = time.time() + TERM_GRACE_SECONDS
    while time.time() < deadline and any(_alive(pid) for pid, _ in found):
        time.sleep(0.2)
    for pid, _ in found:
        with contextlib.suppress(ProcessLookupError):  # it ended within the grace period
            os.kill(pid, signal.SIGKILL)
    return found


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pgid", type=int)
    ap.add_argument("--match", default="")
    a = ap.parse_args()
    for pid, cmd in sweep(a.pgid, [m for m in a.match.split(",") if m]):
        print(f"stopped leftover process {pid}: {cmd[:200]}")


if __name__ == "__main__":
    main()
