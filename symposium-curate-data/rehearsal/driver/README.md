# Rehearsal driver — symposium-curate-data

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
| `p01.md`, `c2-p02.md`, `c2-p03.md` | the turns of `curate-1` |
| `ka-p01.md`, `ka3-p02.md`, `ka3-p03.md` | the turns of `curate-ka`, the known-answer control |
| `hypothesis.txt`, `hypothesis-ka.txt` | each run's hypothesis, as its first prompt gives it |
| `runs/` | what each run leaves, one folder per run; kept on this machine and ignored by git |

## Kept out of the session's sight

The session runs in the QA folder `~/dev/qa-curate`, which holds only the installed skill and its
environment. This folder and the repository around it are not for the session to read: the
watcher, `rehearsal/watch.py`, stops a session that touches either, or the plans.

## What you need

- the `claude` CLI on the path;
- the Symposium skill installed machine-wide (`make deploy-local` in the Symposium repository);
- Symposium's local data server running at `127.0.0.1:8790`, with its server-level user
  `qametabroot` set up on this machine;
- network access: a run queries public literature indexes.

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
COMMUNITY=qa_curate_c2 ./drive.sh curate-1 1 p01.md
COMMUNITY=qa_curate_c2 ./drive.sh curate-1 2 c2-p02.md
COMMUNITY=qa_curate_c2 ./drive.sh curate-1 3 c2-p03.md
```

| Setting | What it is |
|---|---|
| `COMMUNITY` | the communities the run may act in, comma-separated: the new community |
| `HYPOTHESIS` | the hypothesis file, beside this script by default (`hypothesis.txt`); `hypothesis-ka.txt` for the control |
| `KNOWN_ANSWER` | for the control, `rehearsal/known-answer.json`, passed to `check_run.py` |
| `MEMBER` | the member whose record copy is checked; default `qa_member` |
| `MODEL` | the model the session runs on; default `claude-sonnet-5-5` |
| `MAX_USD`, `MAX_MINUTES` | the watcher's ceilings for the turn |
| `QA` | the QA folder; default `~/dev/qa-curate` |

## What a turn leaves

In `runs/<run>/`: `turnNN.jsonl` (the event stream), `turnNN.prompt.md`, `turnNN.reply.md`, `turnNN.watch` (the watcher's verdict, and `turnNN.abort` where it stopped the session), `turnNN.check` (the exact rows reached so far), `rundir/` (the run's folder, copied), `session-id`, and `approved` once the review table is approved.

`drive.sh` exits 0 when the rows reached pass, 4 when one fails or the watcher stopped the session, and 5 when the record sync fails; on 4 or 5 send no further turn.

## After the run

Every exact row, over every turn:

```sh
python3 rehearsal/check_run.py --events runs/<run>/turn01.jsonl [--events …] \
  --run-dir runs/<run>/rundir --record ~/.symposium/member/<community>/qa_member/record \
  --hypothesis rehearsal/driver/hypothesis.txt [--known-answer rehearsal/known-answer.json] \
  --approved-turn $(cat runs/<run>/approved-turn)
```

The judged rows are read against `REHEARSAL.md`.

| Run | Turns | Settings |
|---|---|---|
| `curate-1` | `p01.md`, `c2-p02.md`, `c2-p03.md` | `COMMUNITY` the new community |
| `curate-ka` | `ka-p01.md`, `ka3-p02.md`, `ka3-p03.md` | `HYPOTHESIS=hypothesis-ka.txt`, `KNOWN_ANSWER` |

Each run goes into a community nothing has been published to; where the community name in a prompt is taken, use a new one in both the prompt and `COMMUNITY`.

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
