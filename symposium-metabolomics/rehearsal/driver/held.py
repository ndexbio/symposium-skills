#!/usr/bin/env python3
"""End a headless session that a background gate is holding open after its turn is done.

    held.py --events <turn.jsonl> --pid <claude pid> [--idle 180]
            [--pgid <session's process group>]

A session that runs `gate --watch` as a background command has written its turn's result, yet its
process stays open while the gate runs. Once the stream holds a result of a turn that did work
(`num_turns` above 0), has then stayed unwritten for --idle seconds, and every command the session
started that is still running is a `gate --watch`, this ends the session
(SIGINT, then SIGTERM five seconds later) and stops each `gate --watch` process the session
started, found among its descendants, then the session's whole process group and every process
whose command line contains one of the comma-separated texts in the environment's SWEEP_MATCH
(sweep.py), so the driver goes on to its checks. A session still writing is left alone: a turn
that carries on after a background notice writes again, and the idle time starts over. A session
waiting on any other command it started, such as a model fit run as a background task, is left
alone however long it is silent: Claude Code wakes the session when that command ends, and the
session writes again (the watcher's --max-usd and --max-minutes still bound it). It exits when the
session ends. Standard library only.
"""

import argparse
import json
import os
import signal
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sweep import sweep  # noqa: E402


def done(path):
    try:
        with open(path, encoding="utf-8") as f:
            for line in f:
                if '"type":"result"' not in line.replace(" ", ""):
                    continue
                try:
                    if (json.loads(line).get("num_turns") or 0) > 0:
                        return True
                except ValueError:
                    continue
    except OSError:
        pass
    return False


def alive(pid):
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False


def table():
    """The process table: ({parent pid: [child pids]}, {pid: command})."""
    out = subprocess.run(["ps", "-A", "-o", "pid=,ppid=,command="], capture_output=True, text=True).stdout
    children, command = {}, {}
    for line in out.splitlines():
        parts = line.split(None, 2)
        if len(parts) < 2:
            continue
        p, pp = int(parts[0]), int(parts[1])
        children.setdefault(pp, []).append(p)
        command[p] = parts[2] if len(parts) > 2 else ""
    return children, command


def descendants(pid, processes=None):
    """(pid, command) of every process below pid."""
    children, command = processes or table()
    found, todo = [], [pid]
    while todo:
        for c in children.get(todo.pop(), []):
            found.append((c, command.get(c, "")))
            todo.append(c)
    return found


def working(pid, processes=None):
    """The commands the session started that are still running and are not a `gate --watch`:
    each child of the session (a command it runs; a headless session has no other children) whose
    command, and every command below it, names no `gate --watch`. -> [(pid, command)]"""
    processes = processes or table()
    children, command = processes
    out = []
    for child in children.get(pid, []):
        below = [command.get(child, "")] + [cmd for _, cmd in descendants(child, processes)]
        if not any("gate --watch" in cmd for cmd in below):
            out.append((child, command.get(child, "")))
    return out


def end(pid):
    gates = [p for p, cmd in descendants(pid) if "gate --watch" in cmd]
    for sig, wait in ((signal.SIGINT, 5), (signal.SIGTERM, 0)):
        if not alive(pid):
            break
        os.kill(pid, sig)
        for _ in range(wait):
            time.sleep(1)
            if not alive(pid):
                break
    for g in gates:
        try:
            os.kill(g, signal.SIGTERM)
        except ProcessLookupError:
            pass
    return gates


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--events", required=True)
    ap.add_argument("--pid", type=int, required=True)
    ap.add_argument("--idle", type=float, default=180)
    ap.add_argument("--pgid", type=int)
    a = ap.parse_args()
    while alive(a.pid):
        time.sleep(min(5, max(1, a.idle / 3)))
        if not done(a.events):
            continue
        try:
            idle = time.time() - os.path.getmtime(a.events)
        except OSError:
            continue
        if idle >= a.idle and not working(a.pid):
            gates = end(a.pid)
            print(f"held: the session wrote its result and stayed open {int(idle)}s; ended it and stopped "
                  f"{len(gates)} gate process(es)")
            for pid, cmd in sweep(a.pgid, [m for m in os.environ.get("SWEEP_MATCH", "").split(",") if m]):
                print(f"stopped leftover process {pid}: {cmd[:200]}")
            return


if __name__ == "__main__":
    main()
