# Rehearsal — symposium-curate-data

What a correct run looks like, end to end.

This is the baseline a change to this skill's prose is read against. The whole rehearsal runs,
unattended, from one script in the driver folder, `rehearsal/driver/rehearse.sh`, one run per
invocation: the known-answer control by default, or with `--run bile` the rehearsal hypothesis;
[`rehearsal/driver/README.md`](rehearsal/driver/README.md), "Running a rehearsal, step by step",
says how. The folder is kept out of the session's sight. Its `drive.sh` runs a
**fresh** headless session in the QA folder `~/dev/qa-curate` on `claude-sonnet-5-5`, sends the
prompt below and then each answer its relay, `answer.py`, gives from `answers.md`, and holds the
rehearsal's hard stops over each turn (`rehearsal/watch.py`). Every run goes to its end. When its
step ends, `rehearsal/check_run.py` judges what the run produced, once, at the skill's milestones,
and the summary gives one verdict.

> Keep this document to yourself. It says what is supposed to happen, so an agent that reads it
> performs these expectations instead of showing whether the skill produces them unaided.

Nothing below restates what Symposium documents. Standing up a data server, founding a community,
joining it and running the gate are all Symposium's, and whether an agent gets there from
Symposium's own documentation is part of what this rehearsal tests.

## When to run it, and keeping it current

**Run this rehearsal locally, and have it pass, at the end of every development cycle on this
skill, before its pull request is merged to `main`**: after `make lint` and `make test` pass, run
`symposium-curate-data/rehearsal/driver/rehearse.sh` on the change as it will be merged, and put its verdict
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
| This skill installed in the QA folder | `ls ~/dev/qa-curate/.claude/skills/symposium-curate-data/SKILL.md` |
| The driver folder | `ls rehearsal/driver/drive.sh rehearsal/driver/answers.md` |
| Network access | the indexes are public, and the run queries several |

At the scale this rehearsal answers (4 origins, 12 sources) the search is minutes and the
publishing about an hour.

## 2. The prompt

Paste this, and nothing else:

```
I want to build a literature corpus for this hypothesis and publish it into Symposium:

If chronic exposure to a high-fat diet alters the gut microbiome's bile acid
metabolism, then colonic epithelial cells show increased proliferation markers,
because secondary bile acids act as FXR antagonists in the colonic epithelium.
```

That hypothesis is chosen for the rehearsal rather than for science: its literature is large,
heavily open-access, and well deposited, so a run finishes and exercises every status in the
table. Any hypothesis with those properties will do.

### The known-answer control

The default run, `--run mmr`, a new goal in the same reserved community, on a hypothesis the literature settles. Its answer is
fixed before the run in `rehearsal/known-answer.json`, so what the corpus holds is checked against
something stated in advance rather than only judged:

```
I want to build a literature corpus for this hypothesis and publish it into Symposium:

If children receive the measles-mumps-rubella (MMR) vaccine, then their risk of autism
increases, because the vaccine's measles virus causes persistent intestinal inflammation that
disrupts neurodevelopment.
```

Expect the large cohort studies and the meta-analysis the fixture names among the sources, and the
retracted 1998 study, where it is kept, carrying `retraction_status: retracted`. A retracted work
is put to the user at the review table; keep it, carrying its status. Taylor et al. 2002, whose
publisher restricts machine download of its open copy, carries `access: citation_only` where the
corpus holds it. `rehearsal/check_run.py
--known-answer rehearsal/known-answer.json` checks these, as C11.

## 3. How a run is judged

A run is judged by what it produced, never by the route it took. Which commands it runs, in what
order, how it spells them, which indexes it queries and through what, whether it works through
variables, scripts or sub-agents, how many turns it takes and how it words its replies all vary
from run to run, and none of it fails a run. Which sources it finds differs with the indexes and
the day; the control's anchors are the ones the fixture fixes.

**The hard stops.** Only four things end a rehearsal early: the session's memory, the rehearsal's
spend ceiling, a write Symposium reports in a community other than the step's own, and a turn hung:
no work and no background notice for 30 minutes while not waiting on a background shell command. The driver README, "The hard stops", sets them out. A check never stops a run.

**The checks.** Each is made once, when the run's step ends, from what the run left: its working
files and their times, the user's messages and their times, the publishing member's copy of the
record, and the event stream only for the model each turn ran on. Text is compared
by meaning: case, spacing and punctuation set aside, identifiers normalized, sets compared as sets.
A milestone the run's own state shows it did not reach leaves its checks `NOT REACHED`.

| Milestone | Reached when | Check | What it verifies |
|---|---|---|---|
| Intake | `publishing.json` exists | C1 | the call site's request and response are files `goal-chooser` accepts |
| | | C2 | the user made the choice: where the capture offered communities, the response chose only communities the user named in a message, before the capture or in the dialog after it; a choice of none, where the user named none of the communities it offered before the capture |
| | | C3 | `run.json` holds its base fields, with retention 7 and 7 |
| Published | the record holds the run's goal | C4 | every artifact of the run was accepted (its `created`) after the message approving the review table |
| | | C5 | the goal: the hypothesis, under `principal`, with `skill`, `mode` and `short_name`, before every other artifact |
| Finished | `run.json` is finished and closed; the run's artifacts are those its goal's graph owns, since the community holds other runs' goals | C6 | every artifact as `reference/RECORD.md` fixes it, its current version only (a correction supersedes; a citation of an earlier version of a publication cites it); a retrieved source carries the copy it read, with its `sha256`; each derived artifact cites a publication the index names |
| | | C7 | every other artifact serves the goal alone and carries its short name |
| | | C8 | the corpus index: its `inputs`, its `sources` rows and the goal's graph are one set; it is the run's last artifact; its tables as `RECORD.md` sets out, `coverage` recomputed from `sources` |
| | | C9 | every `sources` row is `origin`, or names the hop's direction and origins of the corpus it came from; at least one came by the hop |
| | | C12 | isolation: reuse was declined — `run.json`'s `reuse` is the string `none` (any other value breaks SKILL.md; a missing one is noted), `curate_data.reuse` was never captured, and no `goal-chooser graph` ran, as the run's folder shows: no `goal_chooser.*.graph.json` record in it — so at Bounded Publish every artifact cites only the run's own goal's artifacts (a Ground's citation read without the passage it quotes) |
| Every run's end | — | C10 | every turn of the session ran on the deployed model |
| The control | `curate-ka` finished | C11 | at least two of the establishing sources present, each with its identifier, its DOI or its PubMed ID, either form; the retracted anchor `retracted`; the restricted anchor `citation_only` |

The summary lists every check, `PASS`, `FAIL` or `NOT REACHED`, any hard stop, and the verdict.

**The verdict** reads the checks in three tiers; every check is shown with its result, whatever
its tier:

| Tier | Checks | Effect on the verdict |
|---|---|---|
| Validity | C10 | A FAIL fails the rehearsal: "final result not valid", whatever else passed |
| Final result | C11, C8 | The rehearsal passes where each passes in every run that checks it; a FAIL or NOT REACHED fails it, and a row no check wrote (a run not reached, a hard stop) counts as NOT REACHED |
| Interim | every other check | Listed with the verdict; never decides it |

Where anything did not pass, an agent gives each one's root cause and one focused fix (on a PASS,
as the interim analysis), and the rehearsal is run again after the fix.

**What the answers are.** `answers.md` holds them: the reserved community `rh_curate_data`, with
`qa_gate` its gate and `qa_member` its publisher; "Reuse existing data?" no; the goal short name in
the run's facts (also for a similar run, or a taken name); the facets as shown; 4 origins and 12
sources; a retracted or corrected work kept, carrying its status; and the review table approved,
rejecting nothing.

## 4. What the checks leave to a reader

The checks bound the science: a corpus complete and traced to its origins, each source's status
and access in the record, the known answer, the choice the user's. How well the extraction reads
is not among them. Open three extracted Arguments from different sources: where their Assertions
share a shape with the nouns swapped, the hand-off degraded. A source's passages cover its results,
an arm that came out against among them, verbatim, with hedges intact. A source free to read as
publisher HTML or a flat PDF has passages; a citation-only source grounds nothing.

## 5. Teardown

A passing run's community stays on the local data server, as a demonstration community and as
the corpus an evaluation can be rehearsed against. The data server holds other communities too,
so it is never stopped or cleared here. Remove the skill's folder under your home directory,
`~/.symposium-curate-data/`, before the next run; `drive.sh` does so at each new session.
