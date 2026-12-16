#!/usr/bin/env python3
"""Stop a session under test at a hard stop: a fault that must end the rehearsal at once.

    watch.py --events <turn.jsonl> [--pid <claude pid>] --community <name>[,<name>...]
             [--max-usd <the run's remaining budget>] [--idle-minutes 30] [--abort-file <path>]
             [--pgid <session's process group>]

Reads the event stream a headless session writes (`claude -p --output-format stream-json
--verbose`) as it grows. When a hard stop fires it writes the reason to the abort file, stops the
session with SIGINT (SIGTERM five seconds later if it is still running), then stops the session's
whole process group (--pgid) and every process whose command line contains one of the
comma-separated texts in the environment's SWEEP_MATCH (driver/sweep.py), and exits 2. It exits 0
when the session ends with nothing tripped.

There are four hard stops, and nothing else stops a session: what a session does wrong
otherwise is for the checks to find once the rehearsal has run (compare.py, integrity.py).

  memory     the machine's free memory falls below SESSION_MIN_FREE_PERCENT, read every second
             as scripts/run_limited.py reads it; below the guard's own 10%, so the guard acts first
  spend      the turn's estimated spend passes --max-usd, what is left of the run's budget. The
             estimate is made from the token counts in the stream and reads low: about half of
             what the CLI reports when the turn ends, so pass about half of what is left.
  community  something is published or stored as a user context of a community this rehearsal
             did not create (--community): the machine's other communities are real, and a
             publication is seen by others and cannot be undone. Reading or naming one is not.
  hung       --idle-minutes (30) with no work and no background notice while the session
             is not waiting on a background shell command (below). Work is any line of the
             session's own, a sub-agent's included; Claude Code's notices (type `system`: its
             start, retries of a stalled API call, background-task notices) are not, so a turn
             whose API calls keep stalling and retrying is hung too. The minutes are counted
             while the machine is awake: sleep never stops a session.

The idle check is the rehearsal's sole stop for a hung or stuck rehearsal run: no other timeout,
turn limit, duration limit or activity check exists. It decides from facts in the session's own
stream, which this rehearsal requires to be Claude Code's, 2.1.288 or later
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
  pending    a background notice has arrived since the session's latest work: the session is
             about to work again

  A  the turn is done where the session's latest work is its result, it is not busy, and no
     wake-up is pending. The session has 60 seconds (awake) to exit by itself, as it does within
     a second when nothing is running; after that the session and every process it left
     running, a gate included, are stopped. Nothing is written to the abort file, and it exits 0.
  B  every line of work and every background notice restarts the clock; while the session is
     waiting the clock is held at zero, since the command's own limit bounds the wait and its
     notice wakes the session. Otherwise --idle-minutes with nothing restarting the clock trips
     the hung stop.

Needs only the standard library.
"""

import argparse
import json
import os
import re
import shlex
import signal
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "scripts"))
sys.path.insert(0, os.path.join(HERE, "driver"))
import run_limited  # noqa: E402  the skill's memory guard: free_percent()
from sweep import sweep  # noqa: E402

# the session's own limit on the machine's free memory, below the guard's MIN_FREE_PERCENT
SESSION_MIN_FREE_PERCENT = 7

# USD per million tokens: input, output, cache read, cache write (one-hour writes, 2x input).
PRICES = {
    "claude-sonnet-5-5": (2.00, 10.00, 0.10, 4.00),
    "claude-opus-5-5": (4.00, 20.00, 0.20, 8.00),
    "claude-fable-5-2": (8.00, 40.00, 0.20, 16.00),
    "claude-haiku-5-5": (0.10, 0.50, 0.01, 0.20),
}
# publishing, whether the tool is named outright, through a shell variable, or from a script's
# own helper; asking for help or for the list of roles is not publishing
PUBLISH = re.compile(r"(?:(?:scripts/main\.py|/symposium|\$\{?\w+\}?)\s+(?:publishing\s+publish|publish(?!\s+--roles|\s+--help|\s+--check)|data\s+put(?!\s+--help))\b"
                     r"|run\(\s*['\"](?:publish|data)['\"])")
ASSIGN = re.compile(r"\b([A-Za-z_]\w*)=['\"]?([^\s'\";&|]+)")
LOOP = re.compile(r"\bfor\s+([A-Za-z_]\w*)\s+in\s+([^;\n]+?)\s*;\s*do\b")


def contexts(text):
    """User contexts a command names, with `for v in a b; do ... $v` loops resolved."""
    m = LOOP.search(text)
    if m:
        var, items = m.groups()
        body = text[:m.start()] + text[m.end():]
        try:
            words = shlex.split(items)
        except ValueError:
            words = items.split()
        for item in words:
            yield from contexts(re.sub(r"\$\{?" + var + r"\b\}?", lambda _m, v=item: v, body))
        return
    yield from CONTEXT.findall(text)
CONTEXT = re.compile(r"--user-context[ =]+['\"]?([A-Za-z0-9_\-]+)(?:/[A-Za-z0-9_\-]+)?")


class Trip(Exception):
    pass


class Done(Exception):
    """The turn wrote its result and nothing can wake it, yet the session has not exited."""


EXIT_SECONDS = 60  # a finished turn's time to exit by itself before it is stopped


# Symposium's standard gate command, however the session spells its path
GATE_WATCH = re.compile(r"(?:/symposium\s+gate|main\.py\s+gate|gate\.py)\b[^;&|\n]*?\s--watch\b")
# the segments of a shell command: split on ;, &&, || and newlines
SEGMENT = re.compile(r"[;\n]|&&|\|\|")


class Watch:
    def __init__(self, a):
        self.a = a
        self.communities = {c for c in a.community.split(",") if c}
        self.usage = {}  # message id -> usage of its last event
        self.memory_checked = 0.0
        # the idle clock: the turn's start, then its latest work; monotonic, so it pauses while the
        # machine sleeps
        self.last_line = time.monotonic()
        self.result = False  # whether the session's latest work is its result
        self.running = {}  # task id -> task type, of the background tasks still running
        self.task_call = {}  # task id -> the tool call that started it
        self.call_command = {}  # tool call id -> its command text
        self.pending = False  # a background notice has arrived since the latest work

    def gate_watcher(self, task):
        """Whether the task's command ends in Symposium's standard gate command."""
        segments = [s for s in SEGMENT.split(self.expand(self.call_command.get(self.task_call.get(task), "")))
                    if s.strip()]
        return bool(segments) and bool(GATE_WATCH.search(segments[-1]))

    def waiting(self):
        """A running background shell command, not a gate watcher: bounded, and its end wakes the session."""
        return any(kind == "local_bash" and not self.gate_watcher(t) for t, kind in self.running.items())

    def busy(self):
        """A running task of any type, not a gate watcher: its end will wake the session."""
        return any(not self.gate_watcher(t) for t in self.running)

    def tick(self):
        self.memory()
        if self.waiting():
            self.last_line = time.monotonic()  # held at zero: the command's end wakes the session
            return
        idle = time.monotonic() - self.last_line
        if self.result and not self.busy() and not self.pending:  # rule A: the turn is done
            if idle >= EXIT_SECONDS:
                raise Done(f"the turn's result was written and nothing could wake it; the session "
                           f"had not exited {idle:.0f} seconds later")
            return
        if idle >= self.a.idle_minutes * 60:  # rule B
            raise Trip(f"hung: no work and no background notice for {idle / 60:.0f} minutes, and no "
                       "background command running that will wake the session")

    def memory(self):
        if time.time() - self.memory_checked < 1:
            return
        self.memory_checked = time.time()
        free = run_limited.free_percent()
        if free < SESSION_MIN_FREE_PERCENT:
            raise Trip(f"memory: machine free memory {free:.0f}%; stopped the session and its processes")

    def cost(self):
        total = 0.0
        for model, u in self.usage.values():
            p = PRICES.get(model) or PRICES["claude-opus-5-5"]
            total += (u.get("input_tokens", 0) * p[0] + u.get("output_tokens", 0) * p[1]
                      + u.get("cache_read_input_tokens", 0) * p[2]
                      + u.get("cache_creation_input_tokens", 0) * p[3]) / 1e6
        return total

    def event(self, o):
        kind = o.get("type")
        if kind != "system":  # Claude Code's own notices are not the session's work
            self.last_line = time.monotonic()
            self.result = kind == "result"
            self.pending = False
        sub = o.get("subtype")
        if sub == "task_started":
            self.task_call[o.get("task_id")] = o.get("tool_use_id")
        elif sub == "background_tasks_changed":
            self.running = {t.get("task_id"): t.get("task_type") for t in o.get("tasks") or []}
        elif sub == "task_notification":
            self.pending = True
            self.last_line = time.monotonic()
        if kind == "assistant":
            m = o.get("message") or {}
            if m.get("id") and m.get("usage"):
                self.usage[m["id"]] = (m.get("model"), m["usage"])
            for c in m.get("content") or []:
                if c.get("type") == "tool_use":
                    self.call_command[c.get("id")] = str((c.get("input") or {}).get("command") or "")
                    self.tool(json.dumps({k: v for k, v in (c.get("input") or {}).items() if k != "description"}, ensure_ascii=False))
        if self.cost() > self.a.max_usd:
            raise Trip(f"spend: the run's budget is spent: this turn's estimate passed ${self.a.max_usd:.2f} (${self.cost():.2f})")

    def expand(self, text):
        """Resolve shell variables assigned in the same command, so `M=c/h; ... --user-context $M` names c."""
        text = text.replace("\\n", "\n")
        for var, val in ASSIGN.findall(text):
            text = re.sub(r"\$\{?" + re.escape(var) + r"\b\}?", lambda m, v=val: v, text)
        return text

    def tool(self, text):
        """A publication or a store into a community this rehearsal did not create."""
        for seg in SEGMENT.split(self.expand(text)):
            if PUBLISH.search(seg):
                for name in contexts(seg):
                    if name not in self.communities and not name.startswith("qametab"):
                        raise Trip(f"community: something is published or stored in {name}, "
                                   f"which this rehearsal did not create ({sorted(self.communities)})")


def lines(path, alive, tick):
    while not os.path.exists(path):
        if not alive():
            return
        tick()
        time.sleep(1)
    with open(path, encoding="utf-8") as f:
        buf = ""
        while True:
            tick()
            chunk = f.readline()
            if chunk:
                buf += chunk
                if buf.endswith("\n"):
                    yield buf
                    buf = ""
                continue
            if not alive():
                return
            time.sleep(1)


def stop(pid):
    for sig, wait in ((signal.SIGINT, 5), (signal.SIGTERM, 0)):
        try:
            os.kill(pid, sig)
        except ProcessLookupError:
            return
        for _ in range(wait):
            time.sleep(1)
            try:
                os.kill(pid, 0)
            except ProcessLookupError:
                return


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--events", required=True)
    ap.add_argument("--pid", type=int)
    ap.add_argument("--community", required=True)
    ap.add_argument("--max-usd", type=float, default=10.0)
    ap.add_argument("--idle-minutes", type=float, default=30.0)
    ap.add_argument("--abort-file")
    ap.add_argument("--pgid", type=int)
    a = ap.parse_args()
    w = Watch(a)

    def alive():
        if not a.pid:
            return False
        try:
            os.kill(a.pid, 0)
            return True
        except ProcessLookupError:
            return False

    def end_session():
        if a.pid:
            stop(a.pid)
        for pid, cmd in sweep(a.pgid, [m for m in os.environ.get("SWEEP_MATCH", "").split(",") if m]):
            print(f"stopped leftover process {pid}: {cmd[:200]}")

    try:
        for line in lines(a.events, alive=alive, tick=w.tick):
            try:
                o = json.loads(line)
            except ValueError:
                continue
            w.event(o)
    except Trip as t:
        msg = f"STOPPED: {t}"
        print(msg)
        if a.abort_file:
            with open(a.abort_file, "w", encoding="utf-8") as f:
                f.write(msg + "\n")
        end_session()
        sys.exit(2)
    except Done as d:
        print(f"ended: {d}")
        end_session()
    print(f"clean: no hard stop (estimated spend ${w.cost():.2f})")


if __name__ == "__main__":
    main()
