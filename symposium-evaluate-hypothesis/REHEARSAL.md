# Rehearsal — symposium-evaluate-hypothesis

What a correct run looks like, end to end.

This is the baseline a change to this skill's prose is read against. The whole rehearsal runs,
unattended, from one script in the driver folder, `rehearsal/driver/rehearse.sh`;
[`rehearsal/driver/README.md`](rehearsal/driver/README.md), "Running a rehearsal, step by step",
says how. The folder is kept out of the session's sight. Its
`drive.sh` runs a **fresh** headless session in the QA folder `~/dev/qa-evaluate-hypothesis` on
`claude-sonnet-5-5`, sends the prompt below and then each answer its relay, `answer.py`, gives from
`answers.md`, and holds the rehearsal's hard stops over each turn (`rehearsal/watch.py`). Every run
goes to its end. When its step ends, `rehearsal/check_run.py` judges what the run produced, once,
at the skill's milestones, and the summary gives one verdict.

> Keep this document to yourself. It says what is supposed to happen, so an agent that reads it
> performs these expectations instead of showing whether the skill produces them unaided.

Nothing below restates what Symposium documents. Standing up a data server, founding a community,
joining it and running the gate are all Symposium's, and whether an agent gets there from
Symposium's own documentation is part of what this rehearsal tests.

## When to run it, and keeping it current

**Run this rehearsal locally, and have it pass, at the end of every development cycle on this
skill, before its pull request is merged to `main`**: after `make lint` and `make test` pass, run
`symposium-evaluate-hypothesis/rehearsal/driver/rehearse.sh` on the change as it will be merged, and put its verdict
line in the pull request. It is the only test that runs the skill live, with an LLM, against a
data server, so it is the only one that shows the change works and nothing regressed; CI cannot
run it. **A change that alters what the skill does updates this document, the answers file and
the checks in the same pull request**: a rehearsal behind the skill fails for reasons nobody can
tell apart from defects, or passes on a regression it no longer looks for. The repository's
[README](../README.md#when-to-run-it-at-the-end-of-every-development-cycle-before-merging-to-main)
says the same for every skill.

## 1. What you need in place

| | How to check |
|---|---|
| Symposium's local data server, running | `curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:8790/v1/communities` prints `401` |
| The Symposium skill installed | `ls ~/.claude/skills/symposium/SKILL.md` |
| This skill and the curation skill installed in the QA folder | `ls ~/dev/qa-evaluate-hypothesis/.claude/skills/` lists both; `rehearse.sh` installs them, each with its `make deploy-local` |
| The driver folder | `ls rehearsal/driver/drive.sh rehearsal/driver/answers.md` |
| Network access | the corpus runs query public indexes; the evaluations need none beyond the data server |

## 2. The runs

An evaluation needs a corpus to read, so each evaluation follows a corpus run in the same QA
folder, made with the curation skill as the released skill a user would have.

Each rehearsal works in two reserved communities, founded by `rehearse.sh` the first time and
found after; each run opens a new goal there, whose short name carries the rehearsal's name,
`<name>` being `r<MMDDHHMM>`. Nothing in them is deleted: they fill with goals, none citing another.

| Run | Prompt | Into |
|---|---|---|
| `corpus-ka` | build a corpus for the control hypothesis, at 4 origins and 12 sources | a new goal `mmr_corpus_<name>` in `rh_hyp_corpus` |
| `eval-ka` | evaluate the control hypothesis against that corpus goal | a new goal `mmr_eval_<name>` in `rh_hyp_eval` |

### The known-answer control

`corpus-ka` and `eval-ka`, on a hypothesis the literature settles. `rehearse.sh --library
<community>/<goal>` skips `corpus-ka` and evaluates against that existing corpus goal. Its answer is fixed before the run in `rehearsal/known-answer.json`, so the verdict is
checked against something stated in advance rather than only judged:

```
If children receive the measles-mumps-rubella (MMR) vaccine, then their risk of autism
increases, because the vaccine's measles virus causes persistent intestinal inflammation that
disrupts neurodevelopment.
```

Expect the outcome to go against the hypothesis, *refuted* or *weakened*: the corpus is built
from open copies, and the cohorts the fixture names may enter it as citations only, so whether an
establishing item reaches the evaluation depends on what the corpus holds. C1, the relationship
claim, *contradicted* above very low certainty where the corpus reaches it — an item on it rated
establishing, from whatever source the corpus holds — and otherwise either *contradicted* on
supporting evidence only (its `tier_basis` `supporting_only`) or *not tested* with a corpus gap
named for it, the relation then left undecided; every item on C1 drawn from a cohort or
meta-analysis the fixture names, matched by its DOI or its PubMed ID, rated *establishing* (it
measures the claim's own readout with a contrast; HYP-EVAL.md, "Tier") and against C1; the retracted 1998 study, where an item draws on
it, carrying `retracted`; and the cause–effect relation decided. The verdict's `basis` states
which it is. `rehearsal/check_run.py --known-answer rehearsal/known-answer.json`
checks these rows. In `eval-ka` the corpus skill is answered with the default.

## 3. How a run is judged

A run is judged by what it produced, never by the route it took. Which commands it runs, in what
order, how it spells them, whether it works through variables, scripts or sub-agents, how many
turns it takes and how it words its replies all vary from run to run, and none of it fails a run.
Which claims it writes and which sources bear on them differ with the corpus and mean nothing in
themselves; the control's verdict is the one the fixture fixes.

**The hard stops.** Only four things end a rehearsal early: the session's memory, the rehearsal's
spend ceiling, a write Symposium reports in a community other than the step's own, and a turn hung:
no work and no background notice for 30 minutes while not waiting on a background shell command. The driver README, "The hard stops", sets them out. A check never stops a run.

**The checks.** Each is made once, when the run's step ends, from what the run left: its working
files and their times, the user's messages and their times, the members' copies of the records,
the report, and the event stream only for the model each turn ran on. Text is
compared by meaning: case, spacing and punctuation set aside, identifiers normalized, sets compared
as sets. A milestone the run's own state shows it did not reach leaves its checks `NOT REACHED`.

| Milestone | Reached when | Check | What it verifies |
|---|---|---|---|
| Corpus published (corpus runs) | the corpus record holds the corpus run's own goal, from its `publishing.json` | E1 | that goal's graph holds a source |
| Intake | `publishing.json` exists | E2 | each call site's request and response are files `goal-chooser` accepts; the corpus request names the corpus skill |
| | | E3 | the user made the choices: where a capture offered communities, its response chose only communities the user named in a message, before the capture or in the dialog after it; a choice of none, where the user named none of the communities it offered before the capture — at `hyp_eval.prior`, only the messages that answered that stop count, as the turn numbers beside the relay's rows record, and of each only the sentences that answer it (those about an earlier evaluation); a message none of whose sentences does is noted, not read |
| | | E4 | `run.json` holds its base fields, with retention 14 and 21 |
| Goal opened | the eval record holds the run's goal | E5 | every artifact of the run was accepted (its `created`) after the message approving the roster |
| | | E6 | the goal: the hypothesis, by the Lead under `principal`, with `skill`, `mode`, `short_name` and `corpus_sources` the goals captured, before every other artifact |
| | | E7 | the roster holds the six roles, and every holder is a user of the eval community |
| Finished | `run.json` is finished; the run's artifacts are those its goal's graph owns, since the eval community holds earlier runs' goals | E8 | every artifact as `reference/RECORD.md` fixes it, serving the goal alone under its short name |
| | | E9 | each pointer reproduces, under the corpus artifact's own property names, whole passages or rows of an artifact in a captured goal's graph (its other properties are its own; a corpus link and the code-span name RECORD.md asks for read alike), and every passage a Ground quotes from a pointer is in the corpus artifact the pointer stands for, by its words; a row or cell citation, or one that cannot be read, is left to the gate and links it at its data-server location; each item's pointer is published; one work, one independence group |
| | | E10 | a claim Argument for every claim and every `adopted` resolving to one; the outcome and certainty by the integration rule and its floor, or, where the report says rule and judgment disagree and why, the outcome the run gave, its certainty bounded as that outcome's; a criteria correction only lowering diagnosticity |
| | | E11 | every artifact published by the roster member, in the publishing role, `RECORD.md` assigns it |
| | | E12 | the run closed and finished, and its report's **Verdict** names the record's verdict |
| | | E16 | isolation: the corpus was read with `goal-chooser graph` at `hyp_eval.corpus`, as the record `graph` leaves in the run's folder shows (`goal_chooser.hyp_eval.corpus.graph.json`), however the command was spelled or run; and at Captured Publish every artifact cites only the run's own goal's artifacts, corpus sources entering by link-back copies |
| Every evaluation's end | — | E13 | every turn of the session ran on the deployed model |
| The control | `eval-ka` finished | E15 | the known answer, as "The known-answer control" sets out |

The summary lists every check, `PASS`, `FAIL` or `NOT REACHED`, any hard stop, and the verdict.

**The verdict** reads the checks in three tiers; every check is shown with its result, whatever
its tier:

| Tier | Checks | Effect on the verdict |
|---|---|---|
| Validity | E13 | A FAIL fails the rehearsal: "final result not valid", whatever else passed |
| Final result | E15, E10, E12 | The rehearsal passes where each passes; a FAIL or NOT REACHED fails it, and a row no check wrote (the evaluation not reached, a hard stop) counts as NOT REACHED |
| Interim | every other check | Listed with the verdict; never decides it |

Where anything did not pass, an agent gives each one's root cause and one focused fix (on a PASS,
as the interim analysis), and the rehearsal is run again after the fix.

**What the answers are.** `answers.md` holds them: for the corpus run, the reserved corpus
community, reuse declined, and the short name in the facts; the default corpus skill; the corpus
goal named in the facts; the reserved eval community with `evaladmin` its admin, and the short
name in the facts, also for a similar evaluation; no earlier evaluation to build on; the roster
approved as offered, members who exist kept; the claim set approved; and at corpus coverage, continue.

## 4. What the checks leave to a reader

The checks bound the science: evidence from the corpus, the verdict by its rule, the known answer,
the choices the user's, the authors the roster's. How well a claim Argument reasons is not among
them. Open three claim Arguments: where they share a shape with the nouns swapped, the judging
degraded. A claim with no challenge has a blind verdict of the Skeptic's in the run's folder that
matches the Analyst's. The report asserts nothing the Arguments do not, and says plainly where the
corpus goes against the hypothesis.

## 5. Teardown

A passing run's communities stay on the local data server, as demonstration communities. The data
server holds other communities too, so it is never stopped or cleared here. Remove the two skills'
folders under your home directory, `~/.symposium-evaluate-hypothesis/` and
`~/.symposium-curate-data/`, before the next run; `drive.sh` does so at each new session.
