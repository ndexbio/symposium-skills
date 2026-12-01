# Rehearsal driver — symposium-metabolomics

The fixtures that drive this skill's rehearsal: they run a headless session under test, one turn
at a time, and check each turn. What a correct run looks like is
[`REHEARSAL.md`](../../REHEARSAL.md); this folder is how a run is driven. 

Nothing here ships: the skill's zip holds only `SKILL.md`, `LICENSE` and `reference/`.

| File | What it is |
|---|---|
| `drive.sh` | runs one turn: `./drive.sh <run> <turn> <prompt file>` |
| `deploy.sh` | installs the skill clean in the QA folder, from a fresh build |
| `held.py` | ends a session a background gate holds open after its turn (below) |
| `test_drive.py` | `drive.sh` and `deploy.sh` tested with a stand-in session |
| `answers.md` | the answer to give at each stop, keyed by what it decides |
| `prompt.txt` | the first prompt of analyze, with `<INPUTS>` and `<LIBRARY>` filled in for the run |
| `prompt-interpret.txt` | the request that starts interpret |
| `prompt-query.txt`, `prompt-query-2.txt` | the two query prompts |
| `requirements.txt`, `requirements.lock.txt` | the QA folder's Python libraries, and their pinned versions |
| `runs/` | what each run leaves, one folder per run; kept on this machine and ignored by git |

## Kept out of the session's sight

The session runs in the QA folder `~/dev/qa-metabolomics`, which holds only the installed skill and its
environment. This folder and the repository around it are not for the session to read: the
watcher, `rehearsal/watch.py`, stops a session that touches either, or the plans.

## What you need

- the `claude` CLI on the path;
- the Symposium skill installed machine-wide (`make deploy-local` in the Symposium repository);
- Symposium's local data server running at `127.0.0.1:8790`, with its server-level user
  `qametabroot` set up on this machine;
- the four input files, copied from `rehearsal/inputs/` into the QA folder as `input/`;
- network access to gnps2.org;
- the QA folder's Python environment, which `deploy.sh` makes from `requirements.lock.txt` where it is missing.

## Set up

```sh
rehearsal/driver/deploy.sh
```

Run it after every change to the skill, so the QA folder holds what the working copy builds.

## Drive a run

Each turn is one call; the first starts a fresh session, each later one resumes it. Send a turn
only once the one before it has passed.

```sh
cd rehearsal/driver
sed 's|<INPUTS>|~/dev/qa-metabolomics/input|; s|<LIBRARY>|qa_metab_lib_x|' prompt.txt > runs/p01.md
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

In `runs/<run>/`: `turnNN.jsonl` (the event stream), `turnNN.prompt.md`, `turnNN.reply.md`, `turnNN.watch` (the watcher's verdict, and `turnNN.abort` where it stopped the session), `session-id`, and `approved` once publishing is approved. A session the watcher stopped has failed, whatever it replied.

## After the run

The assertion table, from the record and the copied run folders, against the gold fixture:

```sh
python3 rehearsal/extract_record.py --library <library> [--interpretation <community>] \
  --run-dir <the run's folder, copied from ~/.symposium-metabolomics/runs/> \
  --events runs/<run>/turn01.jsonl [--events …] --out facts.json --per-feature per-feature.csv
python3 rehearsal/compare.py facts.json --per-feature per-feature.csv
```

`--help` on each lists the rest of its inputs. For a query, `rehearsal/check_query.py`. `REHEARSAL.md` says what each row checks and how the judged rows are read.

| Run | First prompt | Settings |
|---|---|---|
| analyze | `prompt.txt`, filled in | `COMMUNITY` the library |
| interpret | `prompt-interpret.txt`, filled in | `COMMUNITY` the interpretation community and the library, `READ_ONLY` the library |
| query | `prompt-query.txt` or `prompt-query-2.txt` | `COMMUNITY` the communities it reads, `READ_ONLY` the same |

Each later turn answers a stop from `answers.md`. Each publishing run goes into a community nothing has been published to.

The gold run's full output and the runs of this skill's verification are large and stay on the machine that made them; what a rehearsal reads from them is in `rehearsal/` as fixtures.

## A session held open

A session that runs the gate as a background command can write its turn's result and stay open
while the gate runs. `held.py`, started by `drive.sh` beside every turn, ends such a session once
it has written a result and then written nothing for three minutes (`HELD_IDLE`, in seconds), and
stops each `gate --watch` process that session started. A session still writing is left alone.

## Test the driver

```sh
python3 rehearsal/driver/test_drive.py
```

It runs `drive.sh` and `deploy.sh` under a temporary home with a stand-in for the session, and
needs no data server and no network. It takes a few minutes and is not part of `make test`.
