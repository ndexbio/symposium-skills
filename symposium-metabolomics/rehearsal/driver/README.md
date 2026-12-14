# Rehearsal driver — symposium-metabolomics

The fixtures that drive this skill's rehearsal: they run a headless session under test, one turn
at a time, and check each turn. What a correct run looks like is
[`REHEARSAL.md`](../../REHEARSAL.md); this folder is how a run is driven.

Nothing here ships: the skill's zip holds only `SKILL.md`, `LICENSE`, `reference/` and `scripts/`.

| File | What it is |
|---|---|
| `rehearse.sh` | the whole rehearsal, unattended (below) |
| `drive.sh` | runs one turn: `./drive.sh <run> <turn> <prompt file>` |
| `answer.py` | the relay: answers each stop of a run from `answers.md`, with a headless agent that has no tools |
| `fetch_files.py` | fetches the files a community's record cites, for `extract_record.py` |
| `sweep.py` | stops a session's process group, and anything running from the skill's run folders or the QA folder (below) |
| `answers.md` | the answer to give at each stop, keyed by what it decides |
| `prompt.txt` | the first prompt of analyze, with `<INPUTS>`, `<LIBRARY>` and the goal short name filled in for the run |
| `prompt-interpret.txt` | the request that starts interpret, with its communities, the analysis and the goal short name filled in |
| `prompt-query.txt` | the query prompt, with its communities and goals filled in |
| `runs/` | what each run leaves, one folder per run; `runs/rehearsal/` holds the last rehearsal; kept on this machine and ignored by git |

## Running a rehearsal, step by step

Running the rehearsal is the most complete way to run this skill: live, on a real scientific
question. A headless agent session runs each mode on study MSV000082221 and its GNPS2 Everything
Bagel task, and each stop it makes is answered, by a relay, as the skill's author answered it. The check
scripts then check what the session produced by its structure: each step finished, and its
outputs and records (the record, its run state, its reports, the scan's tables and records) exist
and are well formed, as the skill's own instructions define them. They never check a scientific
value or conclusion. When the rehearsal passes (`REHEARSAL.md`, "The verdict": G1 for validity,
and every other check of the planned steps), the skill ran whole.

The skill under test is installed only in the QA folder, `~/dev/qa-metabolomics`, never
machine-wide. Its deploy step creates the QA folder where it is missing and installs there a fresh
build of the working copy with `make deploy-local`, and the four input files. The session builds
the skill's own Python environment, `~/.symposium-metabolomics/runtime/`, through the skill, as a
user's session does. A
machine-wide copy of `symposium-metabolomics` would be loaded in place of the QA folder's, so the
rehearsal would test that copy and not the build. It would also put a build under test into
every other session on the machine. The Symposium skill is the other way round: it is installed
machine-wide, as every skill built on it expects.

### What you need

- Claude Code (`claude`) 2.1.288 or later, the only agent the rehearsal supports. Every session and the relay
  (`answer.py`) run as `claude -p`, and everything that reads a run
  reads Claude Code's headless event stream (`--output-format stream-json --verbose`): the
  watcher's hard stops and its idle check, which relies on the stream's background-command events
  (`background_tasks_changed`, `task_started`, `task_notification`), the integrity check and the
  replies. The rehearsal needs that stream as it is: a Claude Code update that changes it can
  break the rehearsal, and is fixed in the rehearsal's scripts;
- the gate run with Symposium's standard command, `gate --watch` (`/symposium gate --watch`, the
  skill's `main.py gate --watch`, or `gate.py --watch`), as the last segment of its command: the
  idle check recognises a gate watcher by that only;
- no run of your own in `~/.symposium-metabolomics`: the rehearsal cleans that folder, keeping the
  skill's own Python environment, `runtime/`, and its build lock;
- the Symposium skill installed machine-wide (`make deploy-local` in the Symposium repository);
- `symposium-metabolomics` **not** installed machine-wide;
- a container runtime, and Symposium's local data server at `127.0.0.1:8790`, with its
  server-level user `qametabroot` set up on this machine;
- network access to gnps2.org and PyPI, and `python3` 3.12 or later with its venv module, which
  the skill builds its environment with.

The first step checks each of these and stops where one is missing.

### Run it

```sh
symposium-metabolomics/rehearsal/driver/rehearse.sh
```

It needs nothing more (`--help` prints its usage): it runs unattended from its first step to its
summary. `--library <community>/<goal>` names an existing analyze goal of this skill, in a
library joined on this machine as `qa_member`: the analyze steps are then skipped, and the
rehearsal starts at interpret; preflight checks the goal. `--reuse <community>/<goal>` names an
existing analyze goal of this skill for analyze to reuse: the whole rehearsal runs, analyze says yes
to reuse, chooses that goal alone and approves the reuse table it recommends, and its checks add
A6's reuse form and A8; preflight checks the goal, and `runs/rehearsal/variant` keeps the variant
for `--recheck`. `--recheck` runs no session: it runs
the last rehearsal's checks and summary again on what it left, its run folders in `runs/rehearsal/`
and its goals in the reserved communities, keeping its steps' results and replacing its checks';
it is for a fault in the checks, and does not recheck a rehearsal run with `--library`. Each run of
it:

- names the rehearsal `r<MMDDHHMM>`, in UTC; works in two reserved communities on the local data
  server only, `rh_metab_analyze` and `rh_metab_interpret` (`qa_gate` the gate of each, `qa_member`
  its publisher), which the preflight founds the first time and finds after; each run opens a new
  goal in each, `ibd_surgery_<name>` and `ibd_interpret_<name>`, named in its prompt. Nothing in
  them is deleted: the library fills with earlier runs' analyses of the same task, which interpret
  and the query must leave alone;
- runs only where no other rehearsal of this skill is running, holding the lock
  `~/.symposium-rehearsal-lock-metabolomics` while it runs;
- cleans what is local: the previous rehearsal's folder, `runs/rehearsal/`; the skill's run folders,
  `~/.symposium-metabolomics/` but for the skill's own Python environment, `runtime/`, and its build lock, marking the folder with a `.rehearsal` file; and the QA folder, emptied
  of everything, so the session starts with nothing an earlier run left, and builds the skill's environment through the skill itself. The driver's other `runs/` folders are never touched;
- prints its steps and their total estimate, then runs every step.

**Ctrl-C** stops it at once, with the session under test, any gate it started and anything left
running from the run folders or the QA folder; the summary follows. Run it again to start over, from the first step, under a new name.

### What the console shows

Each step's number, name and estimate; for each turn of a run, the prompt sent, word for word, the
`answers.md` rows the relay used, any question `answers.md` does not list (`UNLISTED`, answered
with the session's own recommendation), the reply file and the cost so far, against the run's
budget; for each check step, how many checks passed, failed and were not found. All of it is also
in `runs/rehearsal/log`.

The relay, `answer.py`, is a separate headless agent with no tools, on the same model as the
session under test, run with the project's settings only and no MCP server; it stops the run if
its session reports any tool but EndConversation. It is given the sections of `answers.md` for
the mode, with the run's facts (communities, gate, goal short names) filled into their
`{{placeholders}}` before it reads them; the conversation so far, the last three replies whole and
the earlier ones cut to the part that asks; and the session's last message. It answers the stops
that message asks and only those: each decision given whole, in `answers.md`'s own words; a row
marked `[staged]` only at the stop that asks it; an unlisted question with the session's own
recommendation, or "no preference". It returns each item it answered with the row it used, and
the code checks that each answer holds that row's words, asks once again where one does not, and
logs it as RELAY DRIFT where it still does not. Whether the approval words, "Approve and publish",
are given is decided in code, from the answer, never by the relay's own report. It costs a few
cents a stop.

### The steps

| Step | What it does | Cost | Budget |
|---|---|---|---|
| `preflight` | checks what you need, above, including the Symposium skill's goal isolation levels (0.4.3 or later), and that `~/.symposium-metabolomics` holds only a rehearsal's files; takes the lock; finds the reserved communities, or founds them (admin `qa_gate`, the gate; member `qa_member`) where the server lacks them, and stops where the server and this machine disagree about one | — | — |
| `deploy` | cleans the skill's run folders, keeping its `runtime/`; empties the QA folder; `make deploy-local` into it, and the four inputs from `rehearsal/inputs/` into its `input/` | — | — |
| `analyze` | a new goal `ibd_surgery_<name>` in `rh_metab_analyze`: the first prompt, then each stop relayed, until the closing `Report file:` line or the relay finds the session finished | about $7–11 | $22 |
| `check_analyze` | stops the gates; syncs the library, fetches the files the analysis goal's graph cites, runs `extract_record.py` (with the session's events, and under `--reuse` the reused goal's record) and `compare.py --mode analyze`: A1, A2, A4–A7, and A8 under `--reuse` | — | — |
| `interpret` | interprets that analysis, a new goal `ibd_interpret_<name>` in `rh_metab_interpret` | about $10–13 | $26 |
| `check_interpret` | fetches the files of the analysis's and the interpretation's graphs; `extract_record.py` over both runs, choosing the interpretation by its short name; `compare.py --mode interpret`, which runs the deployed skill's `check_scan.py` on the run folder's copy for I7: I1, I3–I5, I7 | — | — |
| `query` | the query, on the analysis and the interpretation goals, read with `check_query.py --source <community>:<goal>` and the session's events: Q1 | about $1–2 | $4 |
| `summary` | `integrity.py`: G1; then every check's result and the verdict | — | — |

There are no turn limits: a session takes as many stops as it needs, within its run's budget.
A check that does not pass is recorded and the rehearsal goes on; checks never stop it. A step
whose prerequisite was not produced (interpret, say, where analyze published no goal) is NOT
REACHED, and every step that can still run, runs. Only a hard stop (`REHEARSAL.md`, "Hard
stops": memory, a run's spend budget, publishing into a community the rehearsal did not create),
a setup that did not take, or Ctrl-C ends it early, with the summary.

### The summary

Its first line is `REHEARSAL <name>: every step that could run, ran`, `STOPPED at <step>: hard
stop: <reason>` or `STOPPED at <step> (Ctrl-C)`. Next come a `stopped leftover process <pid>:
<command>` line for each process a watcher or a cleanup stopped, and a `memory guard record:
<path>` line for each record the skill's memory guard (`scripts/run_limited.py`) left in a run
folder. Then one line per step (PASS, FAIL, NOT REACHED or STOPPED); every milestone check, PASS,
FAIL or NOT FOUND, with the detail of each in `runs/rehearsal/checks`; what was produced (the
communities, each run's goal short name, the report files, the run folders); the total cost; and
every `UNLISTED` answer.

Last comes one line, `VERDICT:`, from `rehearsal/verdict.py`. The status is mechanical:
`Rehearsal passed.` (exit 0) where no hard stop ended it and every check of the planned steps
passed; otherwise `Rehearsal FAILED: …` (exit 1), naming each check that did not pass and any
hard stop. The checks above it carry each failure's evidence; a failure is traced to its root
cause and fixed there, outside the rehearsal, and the rehearsal is run again. Ctrl-C exits 130.

### Where everything is kept

`runs/rehearsal/` holds the log and every run's folder until the next rehearsal cleans it: copy it
elsewhere first to keep a failed rehearsal's evidence. The communities stay on the local data
server, a record being append-only; nothing outside the rehearsal reads them. The Symposium
sessions for them are added to `~/.symposium/` by `sym` commands. Starting the script approves the
whole rehearsal at the estimate it prints first. A smaller re-run, one turn or one run,
uses `drive.sh` and the check scripts directly, as "One turn at a time" sets out.

## Kept out of the session's sight

The session runs in the QA folder, which holds only the installed skill, its environment and the
inputs. This folder and the repository around it are not for the session to read: the
integrity check, `rehearsal/integrity.py` (G1), fails the rehearsal where a session touched
either, or the plans.

## One turn at a time

`rehearse.sh` drives each turn with `drive.sh`, which can also be run by hand. The first turn
starts a fresh session, each later one resumes it.

```sh
cd rehearsal/driver
sed 's|<INPUTS>|'"$HOME"'/dev/qa-metabolomics/input|g; s|<LIBRARY>|qa_metab_lib_x|g' prompt.txt > runs/p01.md
COMMUNITY=qa_metab_lib_x ./drive.sh analyze-x 1 runs/p01.md
```

| Setting | What it is |
|---|---|
| `COMMUNITY` | the communities the rehearsal created, comma-separated: publishing anywhere else is a hard stop |
| `MODEL` | the model the session runs on; default `claude-sonnet-5-5` |
| `MAX_USD` | what is left of the run's budget, as the watcher estimates spend (about half the real figure); `rehearse.sh` sets it before each turn |
| `IDLE_MINUTES` | how long the rehearsal run's session may show no work and no background notice while it is not waiting on a background shell command, 30 by default: the rehearsal run is then hung, a hard stop (below) |
| `BACKGROUND_WAIT_CEILING_MS` | how long Claude Code waits for a turn's background work (sub-agents and background commands) after the turn's reply before it stops that work, in milliseconds: 1800000 (30 minutes) by default, from 600000 to 3600000 (10 to 60 minutes); preflight refuses any other value |
| `QA` | the QA folder; default `~/dev/qa-metabolomics` |

## What a turn leaves

In `runs/<run>/`: `turnNN.jsonl` (the event stream), `turnNN.prompt.md`, `turnNN.reply.md`,
`turnNN.watch` (the watcher's verdict, and `turnNN.abort` where a hard stop ended the session),
`session-id`, `since` (the session's start, in UTC), `approved` once publishing is approved, and
`rundir/`, the run folder's JSON files, report PDFs, and interpret's scan tables and records (`patterns.csv`, `pattern_members.csv`, `class_levels.csv`, `study_search.csv`), copied after every turn.

The inputs every analysis rests on are in `rehearsal/inputs/` (the user's files) and named, with
their digests, in `rehearsal/inputs.json`.

## The idle stop

The watcher's idle check is the rehearsal's sole stop for a hung or stuck rehearsal run; no other
timeout, turn limit, duration limit or activity check exists. It decides from facts in the
rehearsal run's session stream, not from a guess about silence:

- **What wakes a session:** only its own background work ending or being stopped. Claude Code
  then writes a `task_notification`, and the session takes another turn, even after its reply.
  - A background shell command ends at the limit the session gave it, 30 minutes by default and
    2 hours at most; a foreground command that outlasts its limit is moved into the background
    and is bounded the same way.
  - A background sub-agent has no total limit, but writes its own lines into the stream, which
    count as work, and Claude Code stops one that stalls (after 10 minutes by default) and
    notifies the session.
- **What the watcher keeps:** the background tasks still running, with their type (the latest
  `background_tasks_changed`); each one's command (`task_started`, its `tool_use_id`, that tool
  call's `command`); which of them are **gate watchers**: the command's last segment, split on
  `;`, `&&`, `||` and newlines with shell variables assigned in the command resolved, is
  Symposium's standard `gate --watch`, never judged by the description the session wrote; and
  whether a **wake-up is pending** (a notice has arrived since the session's latest work).
- **Waiting:** a running background shell command that is not a gate watcher. **Busy:** a running
  task of any type, shell command or sub-agent, that is not a gate watcher.
- **Work** is any line of the session's own, a sub-agent's included; Claude Code's notices (type
  `system`: its start, retries of a stalled API call, background-task notices) are not, so a turn
  whose API calls keep stalling and retrying is hung too. The minutes are counted while the
  machine is awake, so a machine that sleeps never stops a session.
- **A. The turn is done** where the session's latest work is its result, it is not busy, and no
  wake-up is pending. The session has 60 awake-seconds to exit by itself, as it does within a
  second when nothing is running; after that the session and every process it left running, a
  gate included, are stopped. Nothing is written to the abort file, and the rehearsal goes on.
  The pending wake-up covers the moment between a background job finishing and the session
  waking to use its result.
- **B. Hung only when nothing bounded keeps the session busy:** every line of work and every
  notice restarts the clock; while the session is waiting it is held at zero, since the
  command's own limit bounds the wait and its notice wakes the session. Otherwise 30 minutes
  (`IDLE_MINUTES`) with nothing restarting the clock is hung: a hard stop, and the rehearsal ends
  with its summary and verdict.
- **The gate** is never watched, only recognised: a gate left running after the reply holds the
  session open but cannot wake it, so it never keeps a turn open, and never trips the stop.

## Memory, and processes left running

`drive.sh` starts each session as the leader of a process group of its own. The watcher reads the
machine's free memory every second, as the skill's memory guard does, and stops the session below
7% (`SESSION_MIN_FREE_PERCENT` in `watch.py`), under the guard's own 10%, so the guard acts first.
On that hard stop and the others, and when the idle stop ends a turn, `sweep.py` stops the session's
whole process group and every process whose command line names the skill's run folders or the QA
folder, which catches a script detached out of the group: SIGTERM, then SIGKILL five seconds
later. `rehearse.sh` runs the same sweep after every step and on Ctrl-C. macOS and Linux.
