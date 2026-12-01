# Rehearsal driver — symposium-metabolomics

The fixtures that drive this skill's rehearsal: they run a headless session under test, one turn
at a time, and check each turn. What a correct run looks like is
[`REHEARSAL.md`](../../REHEARSAL.md); this folder is how a run is driven.

Nothing here ships: the skill's zip holds only `SKILL.md`, `LICENSE` and `reference/`.

| File | What it is |
|---|---|
| `rehearse.sh` | the whole rehearsal, one step at a time (below) |
| `drive.sh` | runs one turn: `./drive.sh <run> <turn> <prompt file>` |
| `deploy.sh` | installs the skill clean in the QA folder, from a fresh build |
| `answer.py` | drafts the user's answer to a stop from `answers.md`, with an answering agent |
| `fetch_files.py` | fetches the files a community's record cites, for `extract_record.py` |
| `held.py` | ends a session a background gate holds open after its turn (below) |
| `test_drive.py` | the scripts here tested with stand-ins for the session, the answering agent and Symposium |
| `answers.md` | the answer to give at each stop, keyed by what it decides |
| `prompt.txt` | the first prompt of analyze, with `<INPUTS>` and `<LIBRARY>` filled in for the run |
| `prompt-interpret.txt` | the request that starts interpret, with `<INTERPRETATION>` filled in |
| `prompt-query.txt`, `prompt-query-2.txt` | the two query prompts, with their communities filled in |
| `decoy/` | the decoy analysis goal and its Data artifact, published in the library before interpret |
| `requirements.txt`, `requirements.lock.txt` | the QA folder's Python libraries, and their pinned versions |
| `runs/` | what each run leaves, one folder per run; kept on this machine and ignored by git |

## Running a rehearsal, step by step

Running the rehearsal is the most complete way to run this skill: live, on a real scientific
question. A headless agent session runs each mode on study MSV000082221 and its GNPS2 Everything
Bagel task, and each stop it makes is answered as the skill's author answered it. The check
scripts then compare everything the session published, its run state and its reports with the
gold run. When every row passes, the skill has no regressions: its analysis, interpretation and
answers agree with what the gold run established, within the tolerances `REHEARSAL.md` sets.

The skill under test is installed only in the QA folder, `~/dev/qa-metabolomics`, never
machine-wide. `deploy.sh` creates the QA folder where it is missing, and installs there a fresh
build of the working copy, with its own Python environment and the four input files. A
machine-wide copy of `symposium-metabolomics` would be loaded in place of the QA folder's, so the
rehearsal would test that copy and not the build. It would also put a build under test into
every other session on the machine. The Symposium skill is the other way round: it is installed
machine-wide, as every skill built on it expects.

### What you need

- an agent CLI that runs a skill headless and records its events; this driver supports Claude
  Code (`claude`), whose event stream the watcher and the check scripts read;
- the Symposium skill installed machine-wide (`make deploy-local` in the Symposium repository);
- `symposium-metabolomics` **not** installed machine-wide;
- a container runtime, and Symposium's local data server at `127.0.0.1:8790`, with its
  server-level user `qametabroot` set up on this machine;
- network access to gnps2.org, and `python3`.

The first step checks each of these and stops where one is missing.

### Run it

```sh
symposium-metabolomics/rehearsal/driver/rehearse.sh [<name>]
```

`<name>` names the rehearsal and its two communities, `qa_metab_lib_<name>` and
`qa_metab_int_<name>`; the default is `r<MMDDHHMM>`, in UTC. The script first asks how the skill's
stops are answered:

- **shown (e):** at each stop it prints the session's message and the answer drafted from
  `answers.md`, with the rows it used; Enter sends it, `e` edits it first, `d` marks the run
  finished, `q` stops;
- **unattended (u):** each drafted answer is sent as it is.

The answering agent is a separate headless session with no tools, given only the session's
last message, `answers.md` and the run's community names; it costs a few cents a stop.

After each step the script prints where the rehearsal stands — the rows passed and failed, the
cost so far — and waits for Enter. `q` stops it; run it again with the same name to carry on from
the next step. A step that fails stops the rehearsal, saying why; after the fix, run `deploy.sh`
and start a new rehearsal under a new name, since every publishing run needs communities nothing
has been published to.

| Step | What it does | Cost |
|---|---|---|
| `preflight` | checks what you need, above | — |
| `deploy` | `deploy.sh`, and the four inputs from `rehearsal/inputs/` into the QA folder's `input/` | — |
| `library` | founds the library community, with its admin `qa_gate` (the gate) and its member `qa_member` | — |
| `analyze` | the first prompt, then each stop answered, until the closing `Report file:` line | about $7–11 |
| `check_analyze` | syncs the library, fetches the files it cites, runs `extract_record.py` and `compare.py --mode analyze` | — |
| `similar` | analyze started again on the library: it must find the similar run and stop; nothing is published | about $1 |
| `decoy` | publishes `decoy/` in the library, through its gate | — |
| `interpret` | founds the interpretation community and interprets the analysis into it, the library read-only | about $10–13 |
| `check_interpret` | `extract_record.py` over both runs, `compare.py --mode interpret` | — |
| `shared` | interprets the analysis into the library itself, under a short name of its own | about $10–13 |
| `check_shared` | the same check, with the library as the interpretation community | — |
| `query`, `query2` | the two queries, each read with `check_query.py` | about $1–2 each |
| `summary` | the communities kept, each session's cost and the total | — |

The exact rows decide a step. The judged rows are printed with each check, in the run's
`compare.txt` or `check.txt`; read them against `REHEARSAL.md`, "3. The expectations". The
rehearsal's log, its state and the answering agent's costs are in `runs/rehearsal-<name>/`.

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
it has written a result and then written nothing for three minutes (`HELD_IDLE`, in seconds), and
stops each `gate --watch` process that session started. A session still writing is left alone.

## Test the driver

```sh
python3 rehearsal/driver/test_drive.py
```

It runs `rehearse.sh`, `drive.sh`, `deploy.sh`, `answer.py` and `fetch_files.py` under a
temporary home with stand-ins for the session, the answering agent and Symposium, and needs no
data server and no network. It takes a few minutes and is not part of `make test`.
