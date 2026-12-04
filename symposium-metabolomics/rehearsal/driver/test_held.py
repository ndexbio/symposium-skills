"""Tests of held.py: it ends a session held open only by a `gate --watch`, and leaves alone a
session waiting on any other command it started.

    python3 -I rehearsal/driver/test_held.py

Each case starts a stand-in session: a process that starts one command and waits, as a headless
session waits on its background task. A turn's result is already in its event stream, which then
stays unwritten. held.py runs against it with a one-second idle time. Standard library only;
exits 0 when every case passes. macOS and Linux.
"""

import json
import os
import pathlib
import subprocess
import sys
import tempfile
import time

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import held  # noqa: E402

# a session: it starts the command it is given, through a shell as the Bash tool does, and waits.
# Each command holds two steps, so its shell stays running with the command line in view, as the
# Bash tool's wrapper shell does (a shell given one step replaces itself with that step).
SESSION = (
    "import subprocess, sys, time\n"
    "subprocess.Popen(['/bin/sh', '-c', sys.argv[1]])\n"
    "try:\n"
    "    time.sleep(120)\n"
    "except KeyboardInterrupt:\n"  # held.py ends a session with SIGINT
    "    pass\n"
)


def start(tmp, command):
    """A stand-in session running `command`, and its event stream: a result of a turn that did
    work, last written a minute ago. -> (the session's process, the stream's path)"""
    events = tmp / "turn.jsonl"
    events.write_text(json.dumps({"type": "result", "num_turns": 3}) + "\n")
    old = time.time() - 60
    os.utime(events, (old, old))
    session = subprocess.Popen([sys.executable, "-I", "-c", SESSION, command])
    deadline = time.time() + 10
    while time.time() < deadline and not held.working(session.pid) and not held.descendants(session.pid):
        time.sleep(0.1)
    return session, events


def run_held(session, events, seconds):
    """held.py against the session for at most `seconds`. -> its exit code, or None while it
    still runs then (it is stopped)."""
    env = {**os.environ, "SWEEP_MATCH": ""}
    h = subprocess.Popen(
        [sys.executable, "-I", str(HERE / "held.py"), "--events", str(events), "--pid", str(session.pid),
         "--idle", "1"],
        env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
    )
    try:
        return h.wait(timeout=seconds), h.stdout.read()
    except subprocess.TimeoutExpired:
        h.kill()
        h.wait()
        return None, ""


def stop(session):
    for pid, _ in held.descendants(session.pid):
        try:
            os.kill(pid, 9)
        except ProcessLookupError:
            pass
    session.kill()
    session.wait()


def case_waiting_on_its_own_command_is_left_alone(tmp):
    # a model fit, run as a background task, that prints nothing for minutes
    session, events = start(tmp, "sleep 60; echo pipeline.py models results tic")
    try:
        code, _ = run_held(session, events, seconds=6)
        alive = session.poll() is None
        still = [cmd for _, cmd in held.descendants(session.pid) if "sleep 60" in cmd]
        ok = code is None and alive and bool(still)
        return ok, f"held.py exit {code}; session alive {alive}; its command running {bool(still)}"
    finally:
        stop(session)


def case_held_open_only_by_a_gate_is_ended(tmp):
    session, events = start(tmp, "sleep 60; echo gate --watch --user-context lab/qa_gate")
    try:
        code, out = run_held(session, events, seconds=20)
        session.wait(timeout=10)
        ok = code == 0 and "ended it" in out
        return ok, f"held.py exit {code}; output {out.strip()!r}"
    finally:
        stop(session)


def case_working_lists_only_commands_that_are_not_a_gate(tmp):
    children = {1: [10, 20, 30], 10: [11], 20: [21], 30: []}
    command = {
        10: "/bin/zsh -c eval 'gate --watch --user-context lab/qa_gate'",
        11: "python3 gate.py",
        20: "/bin/zsh -c eval 'python3 -I run_limited.py code/pipeline.py models'",
        21: "python3 -I code/pipeline.py models",
        30: "/bin/zsh -c eval 'python3 gate.py' # gate --watch",
    }
    got = held.working(1, (children, command))
    ok = got == [(20, command[20])] and held.working(99, (children, command)) == []
    return ok, f"working: {got}"


CASES = [
    ("a session waiting on its own command is left alone", case_waiting_on_its_own_command_is_left_alone),
    ("a session held open only by a gate is ended", case_held_open_only_by_a_gate_is_ended),
    ("working() lists the commands that are not a gate", case_working_lists_only_commands_that_are_not_a_gate),
]


def main():
    ok = 0
    for label, fn in CASES:
        with tempfile.TemporaryDirectory() as tmp:
            good, detail = fn(pathlib.Path(tmp))
        ok += good
        print(f"  [{'ok ' if good else 'FAIL'}] {label}")
        if not good:
            print(f"         {detail}")
    print(f"\n  held.py: {ok}/{len(CASES)}")
    return 0 if ok == len(CASES) else 1


if __name__ == "__main__":
    sys.exit(main())
