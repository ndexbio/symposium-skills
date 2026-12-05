# Rehearsal driver — symposium-evaluate-hypothesis

The fixtures that drive this skill's rehearsal: they run a headless session under test, one turn
at a time, and check each turn. What a correct run looks like is
[`REHEARSAL.md`](../../REHEARSAL.md); this folder is how a run is driven. Its corpus runs use the
curation skill, installed beside this one by `rehearse.sh`.

Nothing here ships: the skill's zip holds only `SKILL.md`, `LICENSE` and `reference/`.

| File | What it is |
|---|---|
| `rehearse.sh` | the whole rehearsal, unattended (below) |
| `drive.sh` | runs one turn: `./drive.sh <run> <turn> <prompt file>` |
| `answer.py` | the relay: answers each stop of a run from `answers.md`, with a headless agent that has no tools |
| `held.py` | ends a session a background gate holds open after its turn (below) |
| `answers.md` | the answer to give at each stop, keyed by what it decides |
| `corpus-p01.md`, `corpus-ka-p01.md` | the first prompts of the corpus runs |
| `eval-p01.md`, `eval2-p01.md`, `eval-ka-p01.md` | the first prompts of the evaluations, with `<CORPUS>` and `<EVAL>` filled in for the run |
| `hypothesis.txt`, `hypothesis-ka.txt` | each run's hypothesis, as its first prompt gives it |
| `runs/` | what each run leaves, one folder per run; `runs/rehearsal/` holds the last rehearsal; kept on this machine and ignored by git |

## Running a rehearsal, step by step

Running the rehearsal is the most complete way to run this skill: live, on two real scientific
questions. A headless agent session builds each corpus with the curation skill, then evaluates the
hypothesis against it; the known-answer control evaluates a hypothesis the literature settles.
Each stop is answered, by a relay, as `answers.md` sets out. The check script then compares
everything the session published and its run state with what `reference/RECORD.md` fixes,
recomputes the outcome by the integration rule, and checks the control against its known answer.
When every row passes, the skill has no regressions.

The skills under test are installed only in the QA folder, `~/dev/qa-evaluate-hypothesis`, never
machine-wide. Its deploy step creates the QA folder where it is missing and installs there fresh
builds of this skill and of the curation skill, each with its `make deploy-local`. A machine-wide copy of
either would be loaded in place of the QA folder's, so the rehearsal would test that copy and not
the build; it would also put a build under test into every other session on the machine. The
Symposium skill is the other way round: it is installed machine-wide, as every skill built on it
expects.

### What you need

- an agent CLI that runs a skill headless and records its events; this driver supports Claude
  Code (`claude`), whose event stream the watcher and the check script read;
- the Symposium skill installed machine-wide (`make deploy-local` in the Symposium repository);
- `symposium-evaluate-hypothesis` and `symposium-curate-data` **not** installed machine-wide, and
  the curation skill's working copy beside this one (`../symposium-curate-data`);
- no run of your own in `~/.symposium-evaluate-hypothesis` or `~/.symposium-curate-data`: the
  rehearsal cleans both folders;
- a container runtime, and Symposium's local data server at `127.0.0.1:8790`, with its
  server-level user `qametabroot` set up on this machine;
- network access to the literature indexes, and `python3`;
- optionally, your own free OpenAlex API key, saved alone in `~/.config/openalex/api_key` before you
  run the rehearsal. Create it at [openalex.org/settings/api](https://openalex.org/settings/api).
  The file sits outside the repository, so git never sees it, and the session under test reads it
  inside each OpenAlex request without showing it. Without it, every request shares OpenAlex's
  small free daily budget with everything on your network, and a rehearsal run after that budget
  is spent finds the open-copy lookup unable to run: the review table says so, and the run goes on.

The first step checks each of these and stops where one is missing.

### Run it

```sh
symposium-evaluate-hypothesis/rehearsal/driver/rehearse.sh
```

It takes no arguments (`--help` prints its usage) and needs nothing more: it runs unattended from
its first step to its summary. Each run of it:

- names the rehearsal `r<MMDDHHMM>`, in UTC; its sessions found four new communities named after
  it, `qa_ecorp_<name>`, `qa_eval_<name>`, `qa_ecka_<name>` and
  `qa_evka_<name>`, on the local data server only;
- cleans what is local: the previous rehearsal's folder, `runs/rehearsal/`; both skills' run
  folders, which it marks with a `.rehearsal` file; and the QA folder, emptied of everything but its
  `.venv/`, so each session starts with nothing an earlier run left, then holding the skills
  `make deploy-local` installs. The driver's other `runs/` folders are never touched;
- prints its steps and their total estimate, then runs every step.

**Ctrl-C** stops it at once, with the session under test and any gate it started; the summary
follows. Run it again to start over, from the first step, under a new name.

### What the console shows

Each step's number, name and estimate; for each turn of a run, the prompt sent, word for word, the
`answers.md` rows the relay used, any question `answers.md` does not list (`UNLISTED`, answered
with the session's own recommendation), the reply file and the cost so far; for each run, the rows
passed and failed. All of it is also in `runs/rehearsal/log`.

The relay, `answer.py`, is a separate headless agent with no tools, on the same model as the
session under test. It is given only the session's last message, `answers.md` and the run's
communities, answers the stop asked and only that stop, and relays the approval words — "I approve
the roster." for an evaluation, "Approve and publish" for a corpus run — only where `answers.md`
approves. It costs a few cents a stop.

### The steps

| Step | What it does | Cost | Turn limit |
|---|---|---|---|
| `preflight` | checks what you need, above, and that the communities' names are unused | — | — |
| `deploy` | cleans both skills' run folders; empties the QA folder but for its `.venv/`; `make deploy-local` of each into it | — | — |
| `corpus_1` | the rehearsal corpus, `corpus-p01.md`, into `qa_ecorp_<name>`, with the curation skill; `check_run.py --corpus-run` | about $6–9 | 6 |
| `eval_1` | `eval-p01.md`: the evaluation against it into `qa_eval_<name>`, until the closing `Report file:` line; `check_run.py` | about $5–7 | 8 |
| `eval_2` | `eval2-p01.md`: the same evaluation into `qa_eval_<name>`, stopped at the similar evaluation; `check_run.py --stopped-at-similar` | about $0.50 | 4 |
| `corpus_ka` | the control's corpus, `corpus-ka-p01.md`, into `qa_ecka_<name>`; `check_run.py --corpus-run` | about $2–4 | 6 |
| `eval_ka` | `eval-ka-p01.md`: the control's evaluation into `qa_evka_<name>`; `check_run.py --known-answer` | about $3–5 | 8 |
| `summary` | the result | — | — |

Every turn is read with `check_run.py --partial` by `drive.sh`. A step fails on a failing row,
`drive.sh`'s exit 4 (a row reached failed, or the watcher stopped the session) or 5 (a record sync
failed), a run past its turn limit, or a setup that did not take; the rehearsal ends there, with
the turn's `.check` shown and the summary.

### The summary

Its first line is `REHEARSAL <name>: PASSED`, `FAILED at <step>: <reason>` or `STOPPED at <step>
(Ctrl-C)`; the exit code is 0, 1 or 130. Then one line per step, what was produced (the
communities, each run's goal short name, the report files, the run folders), the total cost, the
judged rows to read with the files they are in, and every `UNLISTED` answer. PASSED means every
exact row passed and no watcher tripped. The judged rows (the roster, the claim set's audits, the
Skeptic judging unseen, the reasoning in each Argument) are read against `REHEARSAL.md`; a run
whose judged row fails has failed.

### Where everything is kept

`runs/rehearsal/` holds the log and every run's folder until the next rehearsal cleans it: copy it
elsewhere first to keep a failed rehearsal's evidence. The communities stay on the local data
server, a record being append-only; nothing outside the rehearsal reads them. The Symposium
sessions for them are added to `~/.symposium/` by `sym` commands. Starting the script approves the
whole rehearsal at the estimate it prints first. A smaller re-run, one turn or one run,
uses `drive.sh` and `check_run.py` directly, as "One turn at a time" sets out.

## Kept out of the session's sight

The session runs in the QA folder `~/dev/qa-evaluate-hypothesis`, which holds only the installed
skills and their environment. This folder and the repository around it are not for the session to
read: the watcher, `rehearsal/watch.py`, stops a session that touches either, or the plans.

## One turn at a time

`rehearse.sh` drives each turn with `drive.sh`, which can also be run by hand. Each turn is one
call; the first starts a fresh session, each later one resumes it. Send a turn only once the one
before it has passed.

```sh
cd rehearsal/driver
KIND=corpus COMMUNITY=qa_eval_corpus_x ./drive.sh corpus-x 1 corpus-p01.md
sed 's|<CORPUS>|qa_eval_corpus_x|g' eval-p01.md > runs/eval-x-p01.md
KIND=eval COMMUNITY=qa_eval_x,qa_eval_corpus_x READ_ONLY=qa_eval_corpus_x ./drive.sh eval-x 1 runs/eval-x-p01.md
```

| Setting | What it is |
|---|---|
| `KIND` | `eval` (default), a run of this skill, or `corpus`, a run of the curation skill |
| `COMMUNITY` | the communities the run may act in, comma-separated, its own first: the eval community, then the corpus community |
| `READ_ONLY` | the communities it may only read: for an evaluation, the corpus community |
| `HYPOTHESIS` | the hypothesis file, beside this script by default (`hypothesis.txt`); `hypothesis-ka.txt` for the control |
| `KNOWN_ANSWER` | for the control's evaluation, `rehearsal/known-answer.json`, passed to `check_run.py` |
| `STOPPED_AT_SIMILAR` | for the repeat evaluation, which the user stops at the similar-evaluation check |
| `MEMBER` | the member whose record copy is checked; default `lead`, `qa_member` for a corpus run |
| `MODEL` | the model the session runs on; default `claude-sonnet-5-5` |
| `MAX_USD`, `MAX_MINUTES` | the watcher's ceilings for the turn |
| `QA` | the QA folder; default `~/dev/qa-evaluate-hypothesis` |
| `RUNS` | where the runs are kept; default `runs/` beside the script |
| `SYMPOSIUM` | the command that runs Symposium, for the record syncs and for `check_run.py`; default `python3 ~/.claude/skills/symposium/scripts/main.py` |

### What a turn leaves

In `runs/<run>/`: `turnNN.jsonl` (the event stream), `turnNN.prompt.md`, `turnNN.reply.md`, `turnNN.watch` (the watcher's verdict, and `turnNN.abort` where it stopped the session), `turnNN.check` (the exact rows reached so far), `turnNN.sync`, `rundir/` (the run's folder, copied), `session-id`, and `approved` and `approved-turn` once the roster is approved.

`drive.sh` exits 0 when the rows reached pass, 4 when one fails or the watcher stopped the session, and 5 when a record sync fails; on 4 or 5 send no further turn.

### After the run

Every exact row, over every turn:

```sh
python3 rehearsal/check_run.py --events runs/<run>/turn01.jsonl [--events …] \
  --run-dir runs/<run>/rundir --record ~/.symposium/member/<eval community>/lead/record \
  --hypothesis rehearsal/driver/hypothesis.txt \
  [--known-answer rehearsal/known-answer.json] --approved-turn $(cat runs/<run>/approved-turn)
```

`check_run.py` uses Symposium as the session does, through its commands: `goal-chooser response` on a
copy of the run's folder for each call site, and `graph` for the corpus goals, run with the command in
`SYMPOSIUM`.

The judged rows are read against `REHEARSAL.md`. Each run but the repeat evaluation goes into a
community nothing has been published to.

## A session held open

A session that runs the gate as a background command can write its turn's result and stay open
while the gate runs. `held.py`, started by `drive.sh` beside every turn, ends such a session once
it has written a result and then written nothing for three minutes (`HELD_IDLE`, in seconds), and
stops each `gate --watch` process that session started. A session still writing is left alone.
