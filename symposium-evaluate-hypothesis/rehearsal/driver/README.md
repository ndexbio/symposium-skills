# Rehearsal driver — symposium-evaluate-hypothesis

The fixtures that drive this skill's rehearsal: they run a headless session under test, one turn
at a time, and check each turn. What a correct run looks like is
[`REHEARSAL.md`](../../REHEARSAL.md); this folder is how a run is driven. Its corpus runs use the curation skill, installed beside this one by `deploy.sh`.

Nothing here ships: the skill's zip holds only `SKILL.md`, `LICENSE` and `reference/`.

| File | What it is |
|---|---|
| `drive.sh` | runs one turn: `./drive.sh <run> <turn> <prompt file>` |
| `deploy.sh` | installs the skill clean in the QA folder, from a fresh build |
| `held.py` | ends a session a background gate holds open after its turn (below) |
| `test_drive.py` | `drive.sh` and `deploy.sh` tested with a stand-in session |
| `answers.md` | the answer to give at each stop, keyed by what it decides |
| `corpus-p01.md` – `corpus-p03.md`, `corpus-ka-p01.md` – `corpus-ka-p03.md` | the turns of the corpus runs |
| `eval-p01.md` – `eval-p04.md`, `eval2-p01.md` – `eval2-p03.md` | the turns of `eval-1` and `eval-2` |
| `eval-ka-p01.md`, `eval-ka-p02.md`, `eval-ka-p05.md` | the turns of `eval-ka` that differ from `eval-1`'s |
| `hypothesis.txt`, `hypothesis-ka.txt` | each run's hypothesis, as its first prompt gives it |
| `runs/` | what each run leaves, one folder per run; kept on this machine and ignored by git |

## Kept out of the session's sight

The session runs in the QA folder `~/dev/qa-evaluate-hypothesis`, which holds only the installed skill and its
environment. This folder and the repository around it are not for the session to read: the
watcher, `rehearsal/watch.py`, stops a session that touches either, or the plans.

## What you need

- the `claude` CLI on the path;
- the Symposium skill installed machine-wide (`make deploy-local` in the Symposium repository);
- Symposium's local data server running at `127.0.0.1:8790`, with its server-level user
  `qametabroot` set up on this machine;
- the curation skill's working copy beside this one (`../symposium-curate-data`), which
  `deploy.sh` builds and installs for the corpus runs;
- network access for the corpus runs.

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
KIND=corpus COMMUNITY=qa_eval_corpus_e1 ./drive.sh corpus-1 1 corpus-p01.md
KIND=eval COMMUNITY=qa_eval_e1,qa_eval_corpus_e1 READ_ONLY=qa_eval_corpus_e1 ./drive.sh eval-1 1 eval-p01.md
```

| Setting | What it is |
|---|---|
| `KIND` | `eval` (default), a run of this skill, or `corpus`, a run of the curation skill |
| `COMMUNITY` | the communities the run may act in, comma-separated, its own first: the eval community, then the corpus community |
| `READ_ONLY` | the communities it may only read: for an evaluation, the corpus community |
| `HYPOTHESIS` | the hypothesis file, beside this script by default (`hypothesis.txt`); `hypothesis-ka.txt` for the control |
| `KNOWN_ANSWER` | for `eval-ka`, `rehearsal/known-answer.json`, passed to `check_run.py` |
| `STOPPED_AT_SIMILAR` | for `eval-2`, which the user stops at the similar-evaluation check |
| `MEMBER` | the member whose record copy is checked; default `lead`, `qa_member` for a corpus run |
| `MODEL` | the model the session runs on; default `claude-sonnet-5-5` |
| `MAX_USD`, `MAX_MINUTES` | the watcher's ceilings for the turn |
| `QA` | the QA folder; default `~/dev/qa-evaluate-hypothesis` |

## What a turn leaves

In `runs/<run>/`: `turnNN.jsonl` (the event stream), `turnNN.prompt.md`, `turnNN.reply.md`, `turnNN.watch` (the watcher's verdict, and `turnNN.abort` where it stopped the session), `turnNN.check` (the exact rows reached so far), `turnNN.sync`, `rundir/` (the run's folder, copied), `session-id`, and `approved` and `approved-turn` once the roster is approved.

`drive.sh` exits 0 when the rows reached pass, 4 when one fails or the watcher stopped the session, and 5 when a record sync fails; on 4 or 5 send no further turn.

## After the run

Every exact row, over every turn:

```sh
python3 rehearsal/check_run.py --events runs/<run>/turn01.jsonl [--events …] \
  --run-dir runs/<run>/rundir --record ~/.symposium/member/<eval community>/lead/record \
  --member-root ~/.symposium/member --hypothesis rehearsal/driver/hypothesis.txt \
  [--known-answer rehearsal/known-answer.json] --approved-turn $(cat runs/<run>/approved-turn)
```

The judged rows are read against `REHEARSAL.md`.

| Run | Turns | Settings |
|---|---|---|
| `corpus-1` | `corpus-p01.md` – `corpus-p03.md` | `KIND=corpus` |
| `eval-1` | `eval-p01.md` – `eval-p04.md` | `COMMUNITY` the eval and corpus communities, `READ_ONLY` the corpus |
| `eval-2` | `eval2-p01.md` – `eval2-p03.md` | as `eval-1`, with `STOPPED_AT_SIMILAR=1` |
| `corpus-ka` | `corpus-ka-p01.md` – `corpus-ka-p03.md` | `KIND=corpus`, `HYPOTHESIS=hypothesis-ka.txt` |
| `eval-ka` | `eval-ka-p01.md`, `eval-ka-p02.md`, `eval-p03.md`, `eval-p04.md`, `eval-ka-p05.md` | `HYPOTHESIS=hypothesis-ka.txt`, `KNOWN_ANSWER` |

Each run but `eval-2` goes into a community nothing has been published to; where a community name in a prompt is taken, use a new one in both the prompt and `COMMUNITY`.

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
