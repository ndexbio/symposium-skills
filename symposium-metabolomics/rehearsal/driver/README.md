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
| `prompt.txt` | the first prompt of analyze, with `<INPUTS>` and `<LIBRARY>` filled in for the run |
| `prompt-interpret.txt` | the request that starts interpret, with `<INTERPRETATION>` filled in |
| `prompt-query.txt`, `prompt-query-2.txt` | the two query prompts, with their communities filled in |
| `decoy/` | the decoy analysis goal and its Data artifact, published in the library before interpret |
| `runs/` | what each run leaves, one folder per run; `runs/rehearsal/` holds the last rehearsal; kept on this machine and ignored by git |

## Running a rehearsal, step by step

Running the rehearsal is the most complete way to run this skill: live, on a real scientific
question. A headless agent session runs each mode on study MSV000082221 and its GNPS2 Everything
Bagel task, and each stop it makes is answered, by a relay, as the skill's author answered it. The check
scripts then compare everything the session published, its run state and its reports with the
gold run. When every check passes, the skill has no regressions: its analysis, interpretation and
answers agree with what the gold run established, within the tolerances `REHEARSAL.md` sets.

The skill under test is installed only in the QA folder, `~/dev/qa-metabolomics`, never
machine-wide. Its deploy step creates the QA folder where it is missing and installs there a fresh
build of the working copy with `make deploy-local`, a Python environment from the skill's
`requirements.lock.txt`, and the four input files. A
machine-wide copy of `symposium-metabolomics` would be loaded in place of the QA folder's, so the
rehearsal would test that copy and not the build. It would also put a build under test into
every other session on the machine. The Symposium skill is the other way round: it is installed
machine-wide, as every skill built on it expects.

### What you need

- Claude Code (`claude`), the only agent the rehearsal supports. Every session, the relay
  (`answer.py`) and the judge (`judge.py`) run as `claude -p`, and everything that reads a run
  reads Claude Code's headless event stream (`--output-format stream-json --verbose`): the
  watcher's hard stops and its idle check, which relies on the stream's background-command events
  (`background_tasks_changed`, `task_started`, `task_notification`), the integrity check and the
  replies. The rehearsal needs that stream as it is: a Claude Code update that changes it can
  break the rehearsal, and is fixed in the rehearsal's scripts;
- the gate run with Symposium's standard command, `gate --watch` (`/symposium gate --watch`, the
  skill's `main.py gate --watch`, or `gate.py --watch`): the idle check recognises a gate
  watcher by that command only;
- no run of your own in `~/.symposium-metabolomics`: the rehearsal cleans that folder;
- the Symposium skill installed machine-wide (`make deploy-local` in the Symposium repository);
- `symposium-metabolomics` **not** installed machine-wide;
- a container runtime, and Symposium's local data server at `127.0.0.1:8790`, with its
  server-level user `qametabroot` set up on this machine;
- network access to gnps2.org, and `python3`.

The first step checks each of these and stops where one is missing.

### Run it

```sh
symposium-metabolomics/rehearsal/driver/rehearse.sh
```

It takes no arguments (`--help` prints its usage) and needs nothing more: it runs unattended from
its first step to its summary. Each run of it:

- names the rehearsal `r<MMDDHHMM>`, in UTC, and its two new communities after it,
  `qa_mlib_<name>` and `qa_mint_<name>`, on the local data server only;
- cleans what is local: the previous rehearsal's folder, `runs/rehearsal/`; the skill's run folders,
  `~/.symposium-metabolomics/`, which it marks with a `.rehearsal` file; and the QA folder, emptied of everything but its
  `.venv/`, so the session starts with nothing an earlier run left. The driver's other `runs/` folders are never touched;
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
session under test. It is given only the session's last message, `answers.md` and the run's
communities, answers the stop asked and only that stop, and relays the approval words, "Approve
and publish", only where `answers.md` approves. It costs a few cents a stop.

### The steps

| Step | What it does | Cost | Budget |
|---|---|---|---|
| `preflight` | checks what you need, above, that `~/.symposium-metabolomics` holds only a rehearsal's files, and that the communities' names are unused | — | — |
| `deploy` | cleans the skill's run folders; empties the QA folder but for its `.venv/`; `make deploy-local` into it, its Python environment where it is missing, and the four inputs from `rehearsal/inputs/` into its `input/` | — | — |
| `library` | founds the library community, with its admin `qa_gate` (the gate) and its member `qa_member` | — | — |
| `analyze` | the first prompt, then each stop relayed, until the closing `Report file:` line or the relay finds the session finished | about $7–11 | $22 |
| `check_analyze` | syncs the library, fetches the files it cites, runs `extract_record.py` and `compare.py --mode analyze`: A1–A5 | — | — |
| `similar` | analyze started again on the library: it must find the similar run and stop; `check_similar.py`: S1 | about $1 | $2 |
| `decoy` | publishes `decoy/` in the library, through its gate | — | — |
| `interpret` | founds the interpretation community and interprets the analysis into it | about $10–13 | $26 |
| `check_interpret` | `extract_record.py` over both runs, `judge.py`, `compare.py --mode interpret`: I1–I6 | — | — |
| `shared` | interprets the analysis into the library itself, under a short name of its own | about $10–13 | $26 |
| `check_shared` | the same checks, with the library as the interpretation community | — | — |
| `query`, `query2` | the two queries, each read with `check_query.py`: Q1 | about $1–2 each | $4 |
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
`Rehearsal passed.` (exit 0) where no hard stop ended it, every step ran and every check passed;
otherwise `Rehearsal FAILED.` (exit 1), followed by the root cause a separate agent, with no
tools, sees in the checks and the steps, to fix first before the rehearsal is run again to
re-verify. Ctrl-C exits 130.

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
| `IDLE_MINUTES` | how long the rehearsal run's session may show no work while nothing could wake it, 30 by default: the rehearsal run is then hung, a hard stop (below) |
| `QA` | the QA folder; default `~/dev/qa-metabolomics` |

## What a turn leaves

In `runs/<run>/`: `turnNN.jsonl` (the event stream), `turnNN.prompt.md`, `turnNN.reply.md`,
`turnNN.watch` (the watcher's verdict, and `turnNN.abort` where a hard stop ended the session),
`session-id`, `since` (the session's start, in UTC), `approved` once publishing is approved, and
`rundir/`, the run folder's JSON files and report PDFs, copied after every turn.

The gold run's full output and the runs of this skill's verification are large and stay on the
machine that made them; what a rehearsal reads from them is in `rehearsal/` as fixtures.

## The idle stop

The watcher's idle check is the rehearsal's sole stop for a hung or stuck rehearsal run; no other
timeout, turn limit, duration limit or activity check exists. It decides from facts in the
rehearsal run's session stream, not from a guess about silence:

- **What wakes a session:** only one of its own background commands ending or being stopped.
  Claude Code then writes a `task_notification`, and the session works again. Each background
  command ends at the time limit the session set when it started it, or earlier; a foreground
  command that outlasts Claude Code's foreground limit is moved into the background and counts
  the same.
- **What the watcher keeps:** the background commands still running (the latest
  `background_tasks_changed`); each one's command text (`task_started`, its `tool_use_id`, that
  tool call's `command`); which of them are gate watchers (Symposium's standard `gate --watch`,
  never judged by the description the session wrote); whether the session is **waiting** (a
  running command is not a gate watcher); and whether a **wake-up is pending** (a notice has
  arrived since the session's latest work).
- **Work** is any line but Claude Code's own notices (type `system`: its start, retries of a
  stalled API call, background-task notices), so a turn whose API calls keep stalling and
  retrying is hung too. The minutes are counted while the machine is awake, so a machine that
  sleeps never stops a session.
- **A. After the reply, the turn is done** where the session's latest work is its result, it
  is not waiting, and no wake-up is pending. The session has 60 awake-seconds to exit by itself,
  as it does within a second when nothing is running; after that the session and every process it
  left running, a gate included, are stopped. Nothing is written to the abort file, and the
  rehearsal goes on. The
  pending wake-up covers the second or two between a background job finishing and the session
  waking to use its result.
- **B. Hung only when nothing can wake the session:** while it is waiting or a wake-up is
  pending, the clock is held at zero, since the command's own time limit bounds the wait and its
  notice wakes the session. Otherwise 30 minutes with no work (`IDLE_MINUTES`) while the session
  is alive is hung: a hard stop, and the rehearsal ends with its summary and verdict.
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
