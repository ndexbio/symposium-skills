# Rehearsal driver — symposium-evaluate-hypothesis

The fixtures that drive this skill's rehearsal: they run a headless session under test, one turn
at a time, hold the rehearsal's hard stops over each turn, and check each run once, when its step
ends. How a run is judged is [`REHEARSAL.md`](../../REHEARSAL.md); this folder is how a run is
driven. Its corpus runs use the curation skill, installed beside this one by `rehearse.sh`.

Nothing here ships: the skill's zip holds only `SKILL.md`, `LICENSE` and `reference/`.

| File | What it is |
|---|---|
| `rehearse.sh` | the whole rehearsal, unattended (below) |
| `drive.sh` | runs one turn under the hard stops: `./drive.sh <run> <turn> <prompt file>` |
| `answer.py` | the relay: answers each stop of a run from `answers.md`, with a headless agent that has no tools |
| `answers.md` | the answer to give at each stop, keyed by what it decides |
| `verdict_tiers.py` | the summary's verdict line, by tier, from the check output |
| `corpus-ka-p01.md` | the first prompt of the corpus run |
| `eval-ka-p01.md` | the first prompt of the evaluation, with `<CORPUS>` and `<EVAL>` filled in for the run |
| `hypothesis-ka.txt` | the evaluation's hypothesis, as its first prompt gives it |
| `runs/` | the last rehearsal's runs, in `runs/rehearsal/`; deleted when the next rehearsal starts, and ignored by git |

## Running a rehearsal, step by step

Running the rehearsal is the most complete way to run this skill: live, on two real scientific
questions. A headless agent session builds each corpus with the curation skill, then evaluates the
hypothesis against it; the known-answer control evaluates a hypothesis the literature settles.
Each stop is answered, by a relay, as `answers.md` sets out. Every run goes to its end; when its
step ends, `check_run.py` judges what it produced at the skill's milestones, and the summary gives
one verdict.

The skills under test are installed only in the QA folder, `~/dev/qa-evaluate-hypothesis`, never
machine-wide. Its deploy step creates the QA folder where it is missing and installs there fresh
builds of this skill and of the curation skill, each with its `make deploy-local`. A machine-wide copy of
either would be loaded in place of the QA folder's, so the rehearsal would test that copy and not
the build; it would also put a build under test into every other session on the machine. The
Symposium skill is the other way round: it is installed machine-wide, as every skill built on it
expects.

### What you need

- Claude Code (`claude`) 2.1.288 or later, the only agent the rehearsal supports. Every session
  and the relay (`answer.py`) run as `claude -p`, and the watcher and the check script read
  Claude Code's headless event stream (`--output-format stream-json --verbose`); the idle check
  relies on its background-task events (`background_tasks_changed`, `task_started`,
  `task_notification`). The rehearsal needs that stream as it is: a Claude Code update that
  changes it can break the rehearsal, and is fixed in the rehearsal's scripts;
- the gate run with Symposium's standard command, `gate --watch` (`/symposium gate --watch`, the
  skill's `main.py gate --watch`, or `gate.py --watch`), as the last segment of its command: the
  idle check recognises a gate watcher by that only;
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

It needs nothing more (`--help` prints its usage): it runs unattended from its first step to its
summary. It rehearses the known-answer control: a corpus run, then the evaluation against it.
`--library <community>/<goal>` names an existing corpus goal of the curation skill whose graph
holds a source, in a community joined on this machine as `qa_member`: the corpus run is then
skipped, and the evaluation reads that goal; preflight checks it. Each run of it:

- names the rehearsal `r<MMDDHHMM>`, in UTC; works in two reserved communities on the local data
  server only, `rh_hyp_corpus` (`qa_gate` its gate, `qa_member` its publisher) and `rh_hyp_eval`
  (`evaladmin` its admin; the skill invites the team on the first run, and keeps it after), which
  the preflight founds the first time and finds after; each run opens a new goal there,
  `mmr_corpus_<name>` and `mmr_eval_<name>`, named in its first prompt. The corpus goal the
  evaluation reads is read from the corpus run's `publishing.json`. Nothing in them is deleted;
- runs only where no other rehearsal of curate-data or evaluate-hypothesis is running: they share
  `~/.symposium-curate-data` and the reserved communities, and hold the lock
  `~/.symposium-rehearsal-lock-curate-eval` while they run;
- deletes every earlier rehearsal's run folders, all of `runs/`; cleans both skills' run folders,
  which it marks with a `.rehearsal` file; and empties the QA folder of everything but its
  `.venv/`, so each session starts with nothing an earlier run left, then holding the skills
  `make deploy-local` installs;
- prints its steps and their total estimate, then runs every step to its end.

**Ctrl-C** stops it at once, with the session under test and any gate it started; the summary
follows. Run it again to start over, from the first step, under a new name.

### The hard stops

Only these end a rehearsal early; each is held by `rehearsal/watch.py` over every turn:

| Stop | When |
|---|---|
| `ram` | the session's processes together hold more than `RAM_GB` (default 8) |
| `spend` | the rehearsal's spend, every session and the relay, reaches `CEILING` (default $40) |
| `community` | Symposium reports a write — a submission, an acceptance by the gate, a file stored — in a community other than the step's own |
| `hung` | the session shows no work and no background notice for `IDLE_MINUTES` (default 30) while it is not waiting on a background shell command |

The idle check is the only stop for a hung or stuck session; no other timeout, turn limit or
check stops a run. It decides from facts in the session's event stream, not from a guess about
silence:

- **What wakes a session:** only its own background work ending or being stopped. Claude Code
  then writes a `task_notification`, and the session takes another turn, even after its reply. A
  background shell command ends at the limit the session gave it, 30 minutes by default and 2
  hours at most. A background sub-agent has no total limit, but writes its own lines into the
  stream, which count as work, and Claude Code stops one that stalls and notifies the session.
- **What the watcher keeps:** the background tasks still running, with their type; each one's
  command; which are **gate watchers** (the command's last segment is Symposium's standard
  `gate --watch`, never judged by the description the session wrote); and whether a **wake-up is
  pending** (a notice has arrived since the session's latest work). **Waiting** is a running
  background shell command that is not a gate watcher; **busy** is a running task of any type
  that is not a gate watcher.
- **Work** is the session's own: its messages, tool calls, tool results and results, a
  sub-agent's included. Claude Code's notices (retries, heartbeats, task notices) are not work.
  The minutes are counted while the machine is awake.
- **The turn is done** where the session's latest work is its result, it is not busy, and no
  wake-up is pending. The session has 60 awake-seconds to exit by itself; after that it and every
  process it left running, a gate among them, are stopped, and the rehearsal goes on.
- **Hung:** every piece of work and every notice restarts the clock; while the session is waiting
  it is held at zero, since the command's own limit bounds the wait. Otherwise `IDLE_MINUTES`
  with nothing restarting the clock is the `hung` stop.

### What the console shows

Each step's number, name and estimate; for each turn of a run, the prompt sent, word for word, the
`answers.md` rows the relay used, any question `answers.md` does not list (`UNLISTED`, answered
with the session's own recommendation), the reply file and the spend so far; for each run, its
checks passed, failed and not reached. All of it is also in `runs/rehearsal/log`.

The relay, `answer.py`, is a separate headless agent with no tools, on the same model as the
session under test, run with the project's settings only and no MCP server; it stops the run if
its session reports any tool but EndConversation. It is given "Every run" and the section of
`answers.md` for the run's kind, with the run's facts (communities, corpus goal, short names,
server) filled into their `{{placeholders}}` before it reads them; the conversation so far, the
last three replies whole and the earlier ones cut to the part that asks; and the session's last
message. It answers the stops that message asks and only those: each decision given whole, in
`answers.md`'s own words; an unlisted question with the session's own recommendation, or "no
preference". It returns each item it answered with the row it used, and the code checks that
each answer holds that row's words, asks once again where one does not, and logs it as RELAY
DRIFT where it still does not. Whether an answer approves publishing — "I approve the roster."
for an evaluation, "Approve and publish" for a corpus run — is read in code from the answer's
words, never from the relay's own report; it marks the turn of the approval. A run ends when the
session finishes or the relay finds it done. It costs a few cents a stop.

### The steps

| Step | What it does | Cost |
|---|---|---|
| `preflight` | checks what you need, above, including the Symposium skill's goal isolation levels (0.4.3 or later); takes the lock; finds the reserved communities, or founds them where the server lacks them, and stops where the server and this machine disagree about one | — |
| `deploy` | cleans both skills' run folders; empties the QA folder but for its `.venv/`; `make deploy-local` of each into it | — |
| `corpus_ka` | the control's corpus, `corpus-ka-p01.md`, a new goal `mmr_corpus_<name>` in `rh_hyp_corpus`; the gates stopped; `check_run.py --corpus-run --run-dir`; skipped with `--library` | about $2–4 |
| `eval_ka` | `eval-ka-p01.md`: the control's evaluation, a new goal `mmr_eval_<name>` in `rh_hyp_eval`; the gates stopped; `check_run.py --known-answer --keys` | about $3–5 |
| `summary` | every check, any hard stop, the verdict by tier, and where anything did not pass the analysis | — |

A run's step ends when the relay says the run is done, when the session has replied to an answer
that tells it to stop, when an evaluation's `run.json` is
finished, or when a turn or the relay fails (noted in the summary). The step's checks are then
made, once; a failing check is recorded and the rehearsal goes on to the next step.

### The summary

Every run's checks, each `PASS`, `FAIL` or `NOT REACHED`, with the evidence under each failure; a
run whose step was never reached is `NOT REACHED` whole. Then any hard stop, the notes, every
`UNLISTED` answer, any RELAY DRIFT, the spend against the ceiling, and one line, `VERDICT:`, by
tier (REHEARSAL.md, "The verdict"; `verdict_tiers.py`): `FAIL: final result not valid` where E13
fails; else `PASS` where E15, E10 and E12 each pass, `FAIL: final result (...)` where any did not;
with the interim checks not passing listed after it. Where anything did not pass, or a hard stop
fired, a headless agent reads the summary and the run folders and gives, for each, its root cause
and one focused fix, then the recommendation to rerun the rehearsal after the fix ("Interim
analysis" where the verdict is PASS); its spend is shown, outside the ceiling. The exit code is 0
on PASS, 1 on FAIL, 130 on Ctrl-C.

### Where everything is kept

`runs/rehearsal/` holds the log, the summary, each run's checks in `checks/`, and every run's
folder, until the next rehearsal deletes it: copy it elsewhere first to keep a failed rehearsal's
evidence. The communities stay on the local data server, a record being append-only; nothing
outside the rehearsal reads them. The Symposium sessions for them are added to `~/.symposium/` by
`sym` commands. Starting the script approves the whole rehearsal at the estimate it prints first,
up to its spend ceiling.

## Kept out of the session's sight

The session runs in the QA folder `~/dev/qa-evaluate-hypothesis`, which holds only the installed
skills and their environment. This folder and the repositories around it are not for the session
to read: a run that opens a file in either skill's source, this folder or the plans fails its
integrity check (`REHEARSAL.md`, "How a run is judged").

## One turn at a time

`rehearse.sh` drives each turn with `drive.sh`, which can also be run by hand. Each turn is one
call; the first starts a fresh session, each later one resumes it.

```sh
cd rehearsal/driver
KIND=corpus COMMUNITY=rh_hyp_corpus SPENT=0 CEILING=40 ./drive.sh corpus-x 1 corpus-ka-p01.md
sed 's|<CORPUS>|qa_eval_corpus_x|g; s|<EVAL>|qa_eval_x|g' eval-ka-p01.md > runs/eval-x-p01.md
KIND=eval COMMUNITY=rh_hyp_eval SPENT=0 CEILING=40 ./drive.sh eval-x 1 runs/eval-x-p01.md
```

| Setting | What it is |
|---|---|
| `KIND` | `eval` (default), a run of this skill, or `corpus`, a run of the curation skill |
| `COMMUNITY` | the one community the step may write in: the eval community, or the corpus community for a corpus run |
| `SPENT`, `CEILING` | what the rehearsal had spent when the turn began, and its spend ceiling |
| `RAM_GB`, `IDLE_MINUTES` | the memory stop, default 8; and the idle check's minutes with no work and no background notice while the session is not waiting on a background shell command, default 30 |
| `BACKGROUND_WAIT_CEILING_MS` | how long Claude Code waits for a turn's background work (sub-agents and background commands) after the turn's reply before it stops that work, in milliseconds: 1800000 (30 minutes) by default, from 600000 to 3600000 (10 to 60 minutes); preflight refuses any other value |
| `MODEL` | the model the session runs on; default `claude-sonnet-5-5` |
| `QA` | the QA folder; default `~/dev/qa-evaluate-hypothesis` |
| `RUNS` | where the runs are kept; default `runs/` beside the script |

### What a turn leaves

In `runs/<run>/`: `turnNN.jsonl` (the event stream), `turnNN.prompt.md` (its file time is when the
message was sent), `turnNN.reply.md`, `turnNN.watch` (what the watcher saw), `turnNN.stop` where a
hard stop fired, `rundir/` (the run's working files and its report, `report.md`, their times kept),
`session-id`; and, from `rehearse.sh`, `keys` (the `answers.md` rows used) and `approved-turn`.

`drive.sh` exits 2 when a hard stop fired, and 0 otherwise.

### After the run

A run's checks, by hand:

```sh
python3 rehearsal/check_run.py --events runs/<run>/turn01.jsonl [--events …] \
  --run-dir runs/<run>/rundir --record ~/.symposium/member/<eval community>/lead/record \
  --hypothesis rehearsal/driver/hypothesis-ka.txt --approved-turn $(cat runs/<run>/approved-turn) \
  [--known-answer rehearsal/known-answer.json]
```

Sync the member's copy of the record first (`/symposium sync --user-context <community>/lead`).
`check_run.py` uses Symposium as the session does, through its commands: `goal-chooser response` on a
copy of the run's folder for each call site, `graph` for the corpus goals, and `users list` for the
eval community, run with the command in `SYMPOSIUM`.
