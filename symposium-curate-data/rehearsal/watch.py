#!/usr/bin/env python3
"""The hard stops of a rehearsal, over one turn of the session under test.

    watch.py --events <turn.jsonl> --pid <claude pid> --community <community>
             --spent <usd> --ceiling <usd> [--ram-gb 8] [--idle-minutes 30]
             --stop-file <path>

Reads the event stream a headless session writes (`claude -p --output-format stream-json
--verbose`) as it grows, and watches the session's processes. These four are the only things that
end a rehearsal early; nothing else here judges the run:

  ram        the memory of the session's processes, together, passes --ram-gb
  spend      the rehearsal's spend passes --ceiling: --spent, what the rehearsal had spent when
             the turn began, plus this turn's spend estimated from the token counts in the stream.
             The estimate reads about half of what the CLI reports when a turn ends, so it is
             doubled.
  community  Symposium reports a write in a community other than --community: a submission
             (`<name>: submitted  symposium-data:…`, or a report whose `decision` is `submitted`
             or `accepted`), an acceptance by the gate (`ACCEPTED -> …`), or a file stored on the
             data server (a `data` report carrying a `citation` and no local `file`). The
             community is the one in the session Symposium names for the command: the first line
             `session: <community>/<handle>` of a free-text report, or the report's `session`. A
             server-level session (`server/<handle>`) founds and invites; it writes no record.
  hung       --idle-minutes (30) with no work and no background notice while the session is
             alive and not waiting on a background shell command (below)

Work is the session's own: its messages, tool calls, tool results and results (the stream's
`assistant`, `user` and `result` lines), a sub-agent's included. Claude Code's notices (retries,
heartbeats, task notices) are not work, so a turn whose API calls keep stalling and retrying is
hung too. The minutes are counted while the machine is awake.

The idle check is the rehearsal's sole stop for a hung or stuck session. It decides from facts in
the session's own stream, which this rehearsal requires to be Claude Code's, 2.1.288 or later
(`background_tasks_changed` lists the background tasks still running with their type,
`task_started` links each to the tool call and so the command that started it,
`task_notification` marks each ending). Only background work ending wakes a headless session. A
background shell command ends at its own limit, 30 minutes by default and 2 hours at most; a
background sub-agent writes its own lines into the stream, and Claude Code stops one that stalls.

  gate       a running task whose command's last segment (split on ;, &&, || and newlines, with
             shell variables assigned in the command resolved) is Symposium's standard gate
             command: `/symposium gate --watch`, the skill's `main.py gate --watch`, or
             `gate.py --watch`; never judged by the description the session wrote. The gate is
             never watched, only recognised.
  waiting    a running background shell command (`local_bash`) that is not a gate watcher
  busy       a running task of any type, shell command or sub-agent, that is not a gate watcher
  pending    a background notice has arrived since the session's latest work

  A  the turn is done where the session's latest work is its result, it is not busy, and no
     wake-up is pending. The session has 60 seconds (awake) to exit by itself, as it does within
     a second when nothing is running; after that the session and every process below it, a gate
     among them, are stopped. That is no stop: nothing is written to --stop-file, and it exits 0.
  B  every piece of work and every background notice restarts the clock; while the session is
     waiting the clock is held at zero, since the command's own limit bounds the wait and its
     notice wakes the session. Otherwise --idle-minutes with nothing restarting the clock is the
     hung stop.

At every stop the session and every process below it, a gate among them, are stopped.

A stop writes `<stop>: <reason>` to --stop-file and exits 2; otherwise it exits 0 once the session
ends. Standard library only.
"""

import argparse
import json
import os
import re
import signal
import subprocess
import sys
import time

# USD per million tokens: input, output, cache read, cache write (one-hour writes, 2x input).
PRICES = {
    "claude-sonnet-5-5": (2.00, 10.00, 0.10, 4.00),
    "claude-opus-5-5": (4.00, 20.00, 0.20, 8.00),
    "claude-fable-5-2": (8.00, 40.00, 0.20, 16.00),
    "claude-haiku-5-5": (0.10, 0.50, 0.01, 0.20),
}
ESTIMATE_FACTOR = 2.0
WORK = ("assistant", "user", "result")
SUBMITTED = re.compile(r"^\s*\S+: submitted\s+symposium-data:", re.M)
ACCEPTED = re.compile(r"^\s*ACCEPTED -> ", re.M)
SESSION_LINE = re.compile(r"^session: (\S+)\s*$", re.M)
EXIT_SECONDS = 60  # a finished turn's time to exit by itself before it is stopped
GATE_WATCH = re.compile(r"(?:/symposium\s+gate|main\.py\s+gate|gate\.py)\b[^;&|\n]*?\s--watch\b")
SEGMENT = re.compile(r"[;\n]|&&|\|\|")  # the segments of a shell command
ASSIGN = re.compile(r"\b([A-Za-z_]\w*)=['\"]?([^\s'\";&|]+)")


class Stop(Exception):
    pass


def descendants(pid):
    """Every process below pid."""
    out = subprocess.run(["ps", "-A", "-o", "pid=,ppid="], capture_output=True, text=True).stdout
    children = {}
    for line in out.splitlines():
        parts = line.split()
        if len(parts) == 2:
            children.setdefault(int(parts[1]), []).append(int(parts[0]))
    found, todo = [], [pid]
    while todo:
        for c in children.get(todo.pop(), []):
            found.append(c)
            todo.append(c)
    return found


def ram_gb(pid):
    pids = {pid, *descendants(pid)}
    out = subprocess.run(["ps", "-A", "-o", "pid=,rss="], capture_output=True, text=True).stdout
    kb = 0
    for line in out.splitlines():
        parts = line.split()
        if len(parts) == 2 and int(parts[0]) in pids:
            kb += int(parts[1])
    return kb / 1024 / 1024


def alive(pid):
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False


def stop_all(pid):
    """The session and every process below it, found before the session goes."""
    below = descendants(pid)
    for sig, wait in ((signal.SIGINT, 5), (signal.SIGTERM, 0)):
        if not alive(pid):
            break
        os.kill(pid, sig)
        for _ in range(wait):
            time.sleep(1)
            if not alive(pid):
                break
    for p in below:
        try:
            os.kill(p, signal.SIGTERM)
        except ProcessLookupError:
            pass


def expand(text):
    """A command with the shell variables it assigns resolved, so `S=…/main.py; $S gate` names main.py."""
    for var, val in ASSIGN.findall(text):
        text = re.sub(r"\$\{?" + re.escape(var) + r"\b\}?", lambda _m, v=val: v, text)
    return text


def reports(text):
    """(session label, report text) for each Symposium report in a tool's output."""
    out = []
    marks = list(SESSION_LINE.finditer(text))
    for k, m in enumerate(marks):
        end = marks[k + 1].start() if k + 1 < len(marks) else len(text)
        out.append((m.group(1), text[m.end():end]))
    for line in text.splitlines():
        line = line.strip()
        if line.startswith("{") and '"session"' in line:
            try:
                o = json.loads(line)
            except ValueError:
                continue
            if isinstance(o, dict) and isinstance(o.get("session"), str):
                out.append((o["session"], o))
    return out


def writes(text):
    """The session labels Symposium reports a write in, in a tool's output."""
    found = []
    for label, body in reports(text):
        if isinstance(body, dict):
            wrote = (body.get("decision") in ("submitted", "accepted")
                     or (str(body.get("citation") or "").startswith("symposium-data:") and "file" not in body))
        else:
            wrote = bool(SUBMITTED.search(body) or ACCEPTED.search(body))
        if wrote:
            found.append(label)
    return found


class Watch:
    def __init__(self, a):
        self.a = a
        self.usage = {}  # message id -> (model, usage of its last event)
        self.result = False  # whether the session's latest work is its result
        # the idle clock: the turn's start, then its latest work or background notice; monotonic,
        # so it pauses while the machine sleeps
        self.last_work = time.monotonic()
        self.running = {}  # task id -> task type, of the background tasks still running
        self.task_call = {}  # task id -> the tool call that started it
        self.call_command = {}  # tool call id -> its command text
        self.pending = False  # a background notice has arrived since the latest work

    def turn_spend(self):
        total = 0.0
        for model, u in self.usage.values():
            p = PRICES.get(model) or PRICES["claude-opus-5-5"]
            total += (u.get("input_tokens", 0) * p[0] + u.get("output_tokens", 0) * p[1]
                      + u.get("cache_read_input_tokens", 0) * p[2]
                      + u.get("cache_creation_input_tokens", 0) * p[3]) / 1e6
        return total * ESTIMATE_FACTOR

    def event(self, o):
        """Takes one line of the stream."""
        kind = o.get("type")
        if kind in WORK:
            self.result = kind == "result"
            self.last_work = time.monotonic()
            self.pending = False
        sub = o.get("subtype")
        if sub == "task_started":
            self.task_call[o.get("task_id")] = o.get("tool_use_id")
        elif sub == "background_tasks_changed":
            self.running = {t.get("task_id"): t.get("task_type") for t in o.get("tasks") or []}
        elif sub == "task_notification":
            self.pending = True
            self.last_work = time.monotonic()
        m = o.get("message") if isinstance(o.get("message"), dict) else {}
        if kind == "assistant":
            if m.get("id") and m.get("usage"):
                self.usage[m["id"]] = (m.get("model"), m["usage"])
            for c in m.get("content") or []:
                if isinstance(c, dict) and c.get("type") == "tool_use":
                    self.call_command[c.get("id")] = str((c.get("input") or {}).get("command") or "")
        if kind == "user":
            for c in m.get("content") or []:
                if isinstance(c, dict) and c.get("type") == "tool_result":
                    body = c.get("content")
                    if isinstance(body, list):
                        body = "\n".join(x.get("text", "") for x in body if isinstance(x, dict))
                    for label in writes(str(body or "")):
                        community, _, _ = label.partition("/")
                        if community != "server" and community != self.a.community:
                            raise Stop(f"community: Symposium reports a write in {community} "
                                       f"(session {label}); this step works in {self.a.community}")
        spent = self.a.spent + self.turn_spend()
        if spent >= self.a.ceiling:
            raise Stop(f"spend: the rehearsal's spend reached ${spent:.2f}, its ceiling is ${self.a.ceiling:.2f}")

    def gate_watcher(self, task):
        """Whether the task's command ends in Symposium's standard gate command."""
        segments = [s for s in SEGMENT.split(expand(self.call_command.get(self.task_call.get(task), "")))
                    if s.strip()]
        return bool(segments) and bool(GATE_WATCH.search(segments[-1]))

    def waiting(self):
        """A running background shell command, not a gate watcher: bounded, and its end wakes the session."""
        return any(kind == "local_bash" and not self.gate_watcher(t) for t, kind in self.running.items())

    def busy(self):
        """A running task of any type, not a gate watcher: its end will wake the session."""
        return any(not self.gate_watcher(t) for t in self.running)

    def tick(self):
        """The idle check: raises the hung stop (rule B); returns whether the turn is done (rule A)."""
        now = time.monotonic()
        if self.waiting():
            self.last_work = now  # held at zero: the command's end wakes the session
            return False
        idle = now - self.last_work
        if self.result and not self.busy() and not self.pending:
            return idle >= EXIT_SECONDS
        if idle >= self.a.idle_minutes * 60:
            raise Stop(f"hung: no work and no background notice for {idle / 60:.0f} minutes, and no "
                       "background command running that will wake the session")
        return False

    def memory(self):
        gb = ram_gb(self.a.pid)
        if gb > self.a.ram_gb:
            raise Stop(f"ram: the session's processes hold {gb:.1f} GB, past {self.a.ram_gb:g} GB")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--events", required=True)
    ap.add_argument("--pid", type=int, required=True)
    ap.add_argument("--community", required=True)
    ap.add_argument("--spent", type=float, required=True)
    ap.add_argument("--ceiling", type=float, required=True)
    ap.add_argument("--ram-gb", type=float, default=8.0)
    ap.add_argument("--idle-minutes", type=float, default=30.0)
    ap.add_argument("--stop-file", required=True)
    a = ap.parse_args()
    w = Watch(a)
    last_ram = time.monotonic()
    f, buf = None, ""
    try:
        while alive(a.pid):
            if f is None and os.path.exists(a.events):
                f = open(a.events, encoding="utf-8")
            chunk = f.readline() if f else ""
            if chunk:
                buf += chunk
                if buf.endswith("\n"):
                    try:
                        o = json.loads(buf)
                    except ValueError:
                        o = None
                    buf = ""
                    if isinstance(o, dict):
                        w.event(o)
                continue
            now = time.monotonic()
            if now - last_ram >= 10:
                last_ram = now
                w.memory()
            if w.tick():
                print(f"ended: the turn's result was written and nothing could wake it; the session had not "
                      f"exited {EXIT_SECONDS} seconds later, so it and the processes it left running were stopped")
                stop_all(a.pid)
                return 0
            time.sleep(2)
        # the lines the session wrote as it ended
        if f is None and os.path.exists(a.events):
            f = open(a.events, encoding="utf-8")
        for line in (buf + (f.read() if f else "")).splitlines():
            try:
                o = json.loads(line)
            except ValueError:
                continue
            if isinstance(o, dict):
                w.event(o)
    except Stop as s:
        with open(a.stop_file, "w", encoding="utf-8") as out:
            out.write(f"{s}\n")
        print(f"HARD STOP {s}")
        stop_all(a.pid)
        return 2
    print(f"ended: the session ended (this turn's estimated spend ${w.turn_spend():.2f})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
