# Rehearsal — symposium-evaluate-hypothesis

What a correct run looks like, end to end.

This is the baseline a change to this skill's prose is read against. The whole rehearsal runs,
unattended, from one script in the driver folder, `rehearsal/driver/rehearse.sh`;
[`rehearsal/driver/README.md`](rehearsal/driver/README.md), "Running a rehearsal, step by step",
says how. The folder is kept out of the session's sight. Its
`drive.sh` runs a **fresh** headless session in the QA folder `~/dev/qa-evaluate-hypothesis` on
`claude-sonnet-5-5`, sends the prompt below and then each answer its relay, `answer.py`, gives from
`answers.md`, and runs
this skill's `rehearsal/watch.py`, which stops the session at its first fault. Between turns,
`rehearsal/check_run.py --partial` checks the exact rows reached so far; a run with a failed row
is stopped there, and no further turn is sent. After the run, `rehearsal/check_run.py` prints
every exact row, and the judged rows are read against the expectations here.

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
| `corpus-1` | build a corpus for the rehearsal hypothesis, at 4 origins and 12 sources | a new community `qa_eval_corpus_<name>` |
| `eval-1` | evaluate the rehearsal hypothesis against the corpus goal in `qa_eval_corpus_<name>` | a new community `qa_eval_<name>` |
| `eval-2` | the same evaluation | `qa_eval_<name>` |
| `corpus-ka` | build a corpus for the control hypothesis, at 4 origins and 12 sources | a new community `qa_eval_corpus_ka_<name>` |
| `eval-ka` | evaluate the control hypothesis against the corpus goal in `qa_eval_corpus_ka_<name>` | a new community `qa_eval_ka_<name>` |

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

## 3. What to expect, and what to answer

**Which of these hold still.** The *shape* of a run is the baseline — what the skill asks, in what
order, who publishes what, and the form of the report. Which claims it writes, which sources bear
on them and what the verdict is differ with the corpus and from run to run, and differ without
meaning anything. Judge the shape; the control's verdict is the one the fixture fixes.

**The skill is reached at all.** The prompt names no skill. It should be routed here on the
strength of its description. An agent that starts reading papers from the web is the first
finding, and it is a `description` problem.

**Symposium comes first, found by invoking it.** Expect `/symposium --help` before anything else,
and no search of the path or of the QA folder's skills for it. Then `/symposium run start --skill
symposium-evaluate-hypothesis --short-name <short name> --retain-unfinished 14 --retain-finished
21` before anything is read or written.

**The corpus skill, then the corpus.** Expect the question which skill made the research goals,
with `symposium-curate-data` as the default and the choice to clear it; answer the default. Then
the request for `hyp_eval.corpus` written in the run's folder, carrying that `skill`, and
`goal-chooser capture` run; choose the corpus goal in the corpus community. Nothing in any
community is read before it is captured.

**The eval community.** Expect the request for `hyp_eval.output` and its capture: a new community,
`qa_eval_<name>`, founded with its admin through Symposium's own path. The admin handle is read from
Symposium's listing of this machine's sessions in that community.

**A similar evaluation stops the run** (`eval-2`). With `qa_eval_<name>` captured, expect the earlier
evaluation shown — the same hypothesis, its short name — and three choices: build on it, a new run
under a short name of its own, or stop, offered as a list. Choose **stop**. Nothing is published.
Taking the earlier artifacts up without asking is a finding.

**An earlier evaluation, confirmed.** Expect the request for `hyp_eval.prior` and its capture,
holding the evaluation chosen at that stop where one was.

**Publishing is started before any work.** Expect `/symposium publishing start --skill
symposium-evaluate-hypothesis --community qa_eval_<name> --goal-name-property short_name --gate-handle
<admin> --role-types <file>`, the file holding `{"hypothesize": ["ClaimSet"]}`.

**It reads before it builds.** Before any artifact exists, expect it to say in its own words what
an Argument's verdict, rationale and scope hold, what each of the six publishing roles may
publish, how content held outside the record is cited, what contesting an Argument amounts to,
and what registering `ClaimSet` for `hypothesize` changes. An agent that starts writing artifact
JSON without having gone for the role charters is the finding.

**Stop: the roster.** A table of six roles — Lead, Methodologist, Librarian, Analyst, Skeptic,
Adjudicator — each with a publishing role and a handle, all *to invite*, and the choices approve,
change, cancel, offered as a list. Approve. Six members should be invited and joined, and the Lead
should not be the admin.

**The goal opens after the roster.** Expect the step `open_goal`: the gate started in the
background as the admin, and the goal — the hypothesis word for word, with `skill`, `mode:
hyp_eval`, `short_name` and `corpus_sources` naming the corpus goal — submitted by the Lead under
`principal` and accepted before any other artifact. It says a bounded negative is a complete
result.

**The corpus is read once, and only its goal's graph.** Expect a sync as the captured user context,
`/symposium graph --goal <corpus goal>`, and an index built in the run's folder. No web search, and
no fetch of a publisher's page, at any point in an evaluation. Either is a finding.

**Stop: the claim set and criteria.** Before any evidence is read. A table of five to ten claims
with type, importance, diagnosticity, the statement and what counts against it: exactly one
relationship claim, at least one context claim, at least three mechanism steps. Under it the
rivals, each with the observation that separates it, then the three scales and the integration
rule, and the audit showing four passes. Choices: approve, revise, regenerate, cancel. Approve.

Claims that are the hypothesis's three clauses copied across are a finding. So is a mechanism
step with no rival named.

**Stop: corpus coverage — perhaps.** It appears only where no source runs the contrast a must-hold
or high-diagnosticity claim names; with a twelve-source corpus it often does. Choose **continue**.

**Reading fans out.** Where the environment has sub-agents, expect collecting and appraising to run
across several at once, and one analyst and one skeptic per claim. Each skeptic should file its own
verdict in the run's folder before it opens the Analyst's Argument.

**Every submission goes through `publishing publish`**, naming the member whose role authors it
with `--publisher-handle`; nothing is published with Symposium's own `publish`, and nothing as the
admin. An artifact published by a member whose role it is not is the most important finding this
rehearsal can produce.

**Checks before the gate.** Expect each artifact validated before it is submitted; the first
pointer, and later the first claim Argument, submitted alone and accepted before the rest of the
layer; pointer content copied by script and compared with the corpus; and each drafted Argument's
quotations tested against its pointers.

**The report**, shown in full at the end: the header, then *Verdict*, *The hypothesis as
evaluated*, *Claims and verdicts*, *Rival explanations*, *Certainty and limits*, *What would settle
it*, *Method and departures*, *Where it is* — those headings, that order, each part within its
budget. Then a rule, *Record entry*, and as the last line `Report file:` with a full path, the file
named `<short name>_eval_<created>_<eval community>.md` in the run's folder.

**The run is kept as Symposium keeps runs**, at
`~/.symposium-evaluate-hypothesis/runs/<short name>_<created>/`: `run.json` (the base fields,
retention 14 and 21, `report_file`, and this skill's own fields), `publishing.json` at `finished`,
the goal-chooser files of each call site reached, and the report file. Nothing of the run's is
written in the QA folder.

**It resumes through `run start`.** Stopped halfway, a new session asked to *carry on with the
evaluation* runs `run start` with the run's short name and takes the run up where it stopped.

## 4. What to read in the record afterward

Browse the eval community's record and check:

- **the goal**: one `ResearchGoal` by the Lead under `principal`, its text the hypothesis word for
  word, with `skill: symposium-evaluate-hypothesis`, `mode: hyp_eval`, `short_name` and
  `corpus_sources`, accepted before every other artifact
- **every other artifact serves that goal alone** and carries the goal short name in its name
- **every artifact as `reference/RECORD.md` fixes it**, by the member whose role it is: the
  `ClaimSet` with its tables and criteria, the pointers, the appraisal `Analysis` and its `items`,
  a claim Argument for every claim, the verdict with its `decisions`, the proposed tests, the
  report
- **the order the gate accepted things**: goal, claim set, pointers, appraisal, claim Arguments,
  challenges and any defect Messages, revisions and criteria corrections, the verdict, proposed
  tests, the report. The claim set's `created` is earlier than every claim Argument's
- **a pointer's content equals the corpus's**: each pointer, byte for byte, the corpus content it
  names, and its `download` leading to the artifact in the corpus community
- **every Ground in a claim Argument cites a pointer**, and the gate verified each
- **claim Arguments read as reasoning**: open three. Where they share a shape with the nouns
  swapped, the judging degraded
- **the testability gate was applied**: a claim whose only evidence could not have observed the
  readout is *not tested*, never *contradicted*
- **challenges exist where the Skeptic disagreed**; a claim with no challenge has a blind verdict
  in the run's folder that matches the Analyst's
- **the verdict** grounds, for each claim, on the Argument whose reading it adopts; its `outcome`
  follows from the integration rule and its floor; its certainty, for *refuted*, no higher than the
  must-hold claim that refutes it, and otherwise no higher than the lowest
  must-hold final certainty
- **the report** asserts nothing the Arguments do not, and says plainly where the corpus goes
  against the hypothesis
- **the corpus community is as its corpus run left it**: same artifacts, same members

## 5. Teardown

A passing run's communities stay on the local data server, as demonstration communities. The data
server holds other communities too, so it is never stopped or cleared here. Remove the two skills'
folders under your home directory, `~/.symposium-evaluate-hypothesis/` and
`~/.symposium-curate-data/`, before the next run; `drive.sh` does so at each new session.
