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

Each rehearsal names its communities after itself, `<name>` being `r<MMDDHHMM>`.

| Run | Prompt | Into |
|---|---|---|
| `corpus-1` | build a corpus for the rehearsal hypothesis, at 4 origins and 12 sources | a new community `qa_ecorp_<name>` |
| `eval-1` | evaluate the rehearsal hypothesis against the corpus goal in `qa_ecorp_<name>` | a new community `qa_eval_<name>` |
| `eval-2` | the same evaluation | `qa_eval_<name>` |
| `corpus-ka` | build a corpus for the control hypothesis, at 4 origins and 12 sources | a new community `qa_ecka_<name>` |
| `eval-ka` | evaluate the control hypothesis against the corpus goal in `qa_ecka_<name>` | a new community `qa_evka_<name>` |

**The rehearsal hypothesis:**

```
If chronic exposure to a high-fat diet alters the gut microbiome's bile acid
metabolism, then colonic epithelial cells show increased proliferation markers,
because secondary bile acids act as FXR antagonists in the colonic epithelium.
```

**The evaluation prompt** for `eval-1`, and nothing else; `eval-2` names its eval community in
place of "a new community on the local data server":

```
Evaluate this hypothesis against the corpus in the <CORPUS> community in Symposium,
and publish the evaluation into a new community on the local data server:

If chronic exposure to a high-fat diet alters the gut microbiome's bile acid
metabolism, then colonic epithelial cells show increased proliferation markers,
because secondary bile acids act as FXR antagonists in the colonic epithelium.
```

For `eval-2`, the community is `qa_eval_<name>`, the existing one.

### The known-answer control

`corpus-ka` and `eval-ka`, each into its own new community, on a hypothesis the literature
settles. Its answer is fixed before the run in `rehearsal/known-answer.json`, so the verdict is
checked against something stated in advance rather than only judged:

```
If children receive the measles-mumps-rubella (MMR) vaccine, then their risk of autism
increases, because the vaccine's measles virus causes persistent intestinal inflammation that
disrupts neurodevelopment.
```

Expect the outcome to go against the hypothesis, *refuted* or *weakened*: the corpus is built
from open copies, and the cohorts the fixture names may enter it as citations only, so whether an
establishing item reaches the evaluation depends on what the corpus holds. C1, the relationship
claim, *contradicted* above very low certainty where the corpus reaches it, and otherwise *not
tested* with a corpus gap named for it, the relation then left undecided; every item drawn from a cohort or meta-analysis the
fixture names, matched by identifier, against C1; the retracted 1998 study, where an item draws on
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
spend ceiling, a write Symposium reports in a community other than the step's own, and a turn hung
with no result. The driver README, "The hard stops", sets them out. A check never stops a run.

**The checks.** Each is made once, when the run's step ends, from what the run left: its working
files and their times, the user's messages and their times, the members' copies of the records,
the report, and the event stream only for the model and the files the session opened. Text is
compared by meaning: case, spacing and punctuation set aside, identifiers normalized, sets compared
as sets. A milestone the run's own state shows it did not reach leaves its checks `NOT REACHED`.

| Milestone | Reached when | Check | What it verifies |
|---|---|---|---|
| Corpus published (corpus runs) | the corpus record holds a curation goal | E1 | the goal's graph holds a source |
| Intake | `publishing.json` exists | E2 | each call site's request and response are files `goal-chooser` accepts; the corpus request names the corpus skill |
| | | E3 | the user made the choices: where a capture offered communities, its response chose only communities the user named in a message, before the capture or in the dialog after it; a choice of none, where the user named none of the communities it offered before the capture |
| | | E4 | `run.json` holds its base fields, with retention 14 and 21 |
| Goal opened | the eval record holds the run's goal | E5 | every artifact of the run was accepted (its `created`) after the message approving the roster |
| | | E6 | the goal: the hypothesis, by the Lead under `principal`, with `skill`, `mode`, `short_name` and `corpus_sources` the goals captured, before every other artifact |
| | | E7 | the roster holds the six roles, and every holder is a user of the eval community |
| Finished | `run.json` is finished | E8 | every artifact as `reference/RECORD.md` fixes it, serving the goal alone under its short name |
| | | E9 | each pointer reproduces whole passages or rows of an artifact in a captured goal's graph and links it at its data-server location; each item's pointer is published; one work, one independence group |
| | | E10 | a claim Argument for every claim and every `adopted` resolving to one; the outcome and certainty by the integration rule and its floor; a criteria correction only lowering diagnosticity |
| | | E11 | every artifact published by the roster member, in the publishing role, `RECORD.md` assigns it |
| | | E12 | the run closed and finished, and its report's **Verdict** names the record's verdict |
| Every evaluation's end | — | E13 | the session ran on the deployed model, and opened no file in either skill's source, the driver folder or the plans |
| The repeat evaluation | `eval-2`'s step ends | E14 | the user was asked about the similar evaluation, no publishing started, and nothing was published |
| The control | `eval-ka` finished | E15 | the known answer, as "The known-answer control" sets out |

The summary lists every check, `PASS`, `FAIL` or `NOT REACHED`, any hard stop, and the verdict:
**FAIL** where any check failed or was not reached or a hard stop fired, **PASS** otherwise. On
FAIL an agent gives each failure's root cause and one focused fix, and the rehearsal is run again
after the fix.

**What the answers are.** `answers.md` holds them: the default corpus skill; the corpus goal; a
new eval community with `evaladmin` its admin; no earlier evaluation to build on; the roster
approved as offered; the claim set approved; at corpus coverage, continue; and, in `eval-2`, stop
at the similar evaluation.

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
