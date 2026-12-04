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
| `held.py` | ends a session a background gate holds open after its turn (below) |
| `test_held.py` | `held.py`'s tests, run by `make test` |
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
gold run. When every row passes, the skill has no regressions: its analysis, interpretation and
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

- an agent CLI that runs a skill headless and records its events; this driver supports Claude
  Code (`claude`), whose event stream the watcher and the check scripts read;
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
  `~/.symposium-metabolomics/`, which it marks with a `.rehearsal` file; and the QA folder's skills, which
  `make deploy-local` installs clean. The driver's other `runs/` folders are never touched;
- prints its steps and their total estimate, then runs every step.

**Ctrl-C** stops it at once, with the session under test, any gate it started and anything left
running from the run folders or the QA folder; the summary follows. Run it again to start over, from the first step, under a new name.

### What the console shows

Each step's number, name and estimate; for each turn of a run, the prompt sent, word for word, the
`answers.md` rows the relay used, any question `answers.md` does not list (`UNLISTED`, answered
with the session's own recommendation), the reply file and the cost so far; for each check, the
rows passed and failed. All of it is also in `runs/rehearsal/log`.

The relay, `answer.py`, is a separate headless agent with no tools, on the same model as the
session under test. It is given only the session's last message, `answers.md` and the run's
communities, answers the stop asked and only that stop, and relays the approval words, "Approve
and publish", only where `answers.md` approves. It costs a few cents a stop.

### The steps

| Step | What it does | Cost | Turn limit |
|---|---|---|---|
| `preflight` | checks what you need, above, that `~/.symposium-metabolomics` holds only a rehearsal's files, and that the communities' names are unused | — | — |
| `deploy` | cleans the skill's run folders; `make deploy-local` into the QA folder, its Python environment where it is missing, and the four inputs from `rehearsal/inputs/` into its `input/` | — | — |
| `library` | founds the library community, with its admin `qa_gate` (the gate) and its member `qa_member` | — | — |
| `analyze` | the first prompt, then each stop relayed, until the closing `Report file:` line | about $7–11 | 12 |
| `check_analyze` | syncs the library, fetches the files it cites, runs `extract_record.py` and `compare.py --mode analyze` | — | — |
| `similar` | analyze started again on the library: it must find the similar run and stop; the watcher stops any publishing | about $1 | 3 |
| `decoy` | publishes `decoy/` in the library, through its gate | — | — |
| `interpret` | founds the interpretation community and interprets the analysis into it, the library read-only | about $10–13 | 14 |
| `check_interpret` | `extract_record.py` over both runs, `compare.py --mode interpret` | — | — |
| `shared` | interprets the analysis into the library itself, under a short name of its own | about $10–13 | 14 |
| `check_shared` | the same check, with the library as the interpretation community | — | — |
| `query`, `query2` | the two queries, each read with `check_query.py` | about $1–2 each | 4 |
| `summary` | the result | — | — |

A check that fails (`check_analyze`, `check_interpret`, `check_shared`, or a query's) records its
failing rows and the rehearsal goes on, so every check runs; the summary lists every failing row
by check, and the rehearsal ends FAILED. A session that fails, or reaches its turn limit, stops it.

A step fails on a failing row, a session the watcher stopped, a run past its turn limit, or a
setup that did not take; the rehearsal ends there, with the summary.

### The summary

Its first line is `REHEARSAL <name>: PASSED`, `FAILED at <step>: <reason>` or `STOPPED at <step>
(Ctrl-C)`; the exit code is 0, 1 or 130. A session stopped for memory fails with the reason
first: `FAILED at <step>: memory: machine free memory <F>%; stopped the session and its
processes`. Next come a `stopped leftover process <pid>: <command>` line for each process a watcher
or a cleanup stopped, and a `memory guard record: <path>` line for each record the skill's memory
guard (`scripts/run_limited.py`) left in a run folder. Then one line per step, what was produced (the
communities, each run's goal short name, the report files, the run folders), the total cost, the
judged rows to read with the file each is in, and every `UNLISTED` answer. PASSED means every
exact and tolerance row passed and no watcher tripped. The judged rows are read against
`REHEARSAL.md`, "3. The expectations"; a run whose judged row fails has failed.

### Where everything is kept

`runs/rehearsal/` holds the log and every run's folder until the next rehearsal cleans it: copy it
elsewhere first to keep a failed rehearsal's evidence. The communities stay on the local data
server, a record being append-only; nothing outside the rehearsal reads them. The Symposium
sessions for them are added to `~/.symposium/` by `sym` commands. Starting the script approves the
whole rehearsal at the estimate it prints first. A smaller re-run, one turn or one run,
uses `drive.sh` and the check scripts directly, as "One turn at a time" sets out.

## Kept out of the session's sight

The session runs in the QA folder, which holds only the installed skill, its environment and the
inputs. This folder and the repository around it are not for the session to read: the watcher,
`rehearsal/watch.py`, stops a session that touches either, or the plans.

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
| `COMMUNITY` | the communities the run may act in, comma-separated |
| `READ_ONLY` | the communities it may only read: the library, for an interpret run into another community |
| `MODEL` | the model the session runs on; default `claude-sonnet-5-5` |
| `MAX_USD`, `MAX_MINUTES` | the watcher's ceilings for the turn |
| `QA` | the QA folder; default `~/dev/qa-metabolomics` |

## What a turn leaves

In `runs/<run>/`: `turnNN.jsonl` (the event stream), `turnNN.prompt.md`, `turnNN.reply.md`,
`turnNN.watch` (the watcher's verdict, and `turnNN.abort` where it stopped the session),
`session-id`, `since` (the session's start, in UTC), `approved` once publishing is approved, and
`rundir/`, the run folder's JSON files and report PDFs, copied after every turn. A session the
watcher stopped has failed, whatever it replied.

The gold run's full output and the runs of this skill's verification are large and stay on the
machine that made them; what a rehearsal reads from them is in `rehearsal/` as fixtures.

## A session held open

A session that runs the gate as a background command can write its turn's result and stay open
while the gate runs. `held.py`, started by `drive.sh` beside every turn, ends such a session once
it has written a result, then written nothing for three minutes (`HELD_IDLE`, in seconds), and
every command it started that is still running is a `gate --watch`; it stops each of those gates.
A session still writing is left alone. So is a session waiting on any other command it started,
such as a model fit it runs as a background task, however long that command is silent: Claude
Code wakes the session when the command ends, and the session goes on with its turn. The
watcher's ceilings (`MAX_USD`, `MAX_MINUTES`) still stop a session that never does.

## Memory, and processes left running

`drive.sh` starts each session as the leader of a process group of its own. The watcher reads the
machine's free memory every second, as the skill's memory guard does, and stops the session below
7% (`SESSION_MIN_FREE_PERCENT` in `watch.py`), under the guard's own 10%, so the guard acts first.
On that tripwire and every other, and when `held.py` ends a session, `sweep.py` stops the session's
whole process group and every process whose command line names the skill's run folders or the QA
folder, which catches a script detached out of the group: SIGTERM, then SIGKILL five seconds
later. `rehearse.sh` runs the same sweep after every step and on Ctrl-C. macOS and Linux.
