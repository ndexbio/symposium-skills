# Analyze: what it gathers, what it reuses, where it stops

Analyze takes one GNPS2 Everything Bagel task and a question into a library community. What all
modes share — finding this skill's work, one goal per run, keeping the run, publishing on
approval, closing — is in [SKILL.md](../SKILL.md); this document holds what is analyze's own.

## What analyze gathers

1. **The task** — its ID, and its host where the user gives one.
2. **The question.**
3. **The library community**, captured at the call site `analyze.output` ([SKILL.md](../SKILL.md),
   "Finding this skill's work in a community"). Where the captured community is to be created,
   found and join it, taking the user through the paths Symposium documents for standing up a
   data server, founding a community and joining it. Then settle with the user where the
   library's gate runs, and run `/symposium publishing start --skill symposium-metabolomics
   --community <library> --goal-name-property short_name (--gate-handle <h> | --no-gate)
   --size-classes <skill>/reference/size_classes.json`, which
   checks that the goal short name is free there; where it is taken, ask the user for another,
   suggesting one, and run it again with `--goal-short-name <n>`. Check that the run is new ([SKILL.md](../SKILL.md), "A run is new, or it is said to exist already"). The run's goal is
   opened on approval ([SKILL.md](../SKILL.md), "A mode works in its folder, and publishes on
   approval").
4. **Files the task does not hold** — sample metadata, annotations the user prefers to the
   task's own, the injection order and batch of each run, the internal standards used. Ask for
   each once, where the analysis needs it and the task lacks it.

Record them in the working file.

## Reuse, only where the user chooses it

Right after the library is captured, before anything is read or fetched, ask **"Reuse existing
data?"** The answer sets the levels `analyze.output` runs at ([SKILL.md](../SKILL.md), "Finding
this skill's work in a community"), and is recorded in `run.json` as `reuse`, exactly the string
`"none"` or `"goals"` ([SKILL.md](../SKILL.md), "The run, and its working file"); what
`analyze.reuse` captured stays in its response file. Where the user's request already says to
reuse, and names the analyses, that is the answer: it is not asked again (ask nothing twice: [SKILL.md](../SKILL.md),
"The run, and its working file"), and the analyses it names go in the capture's `user_provided`.

- **No:** nothing published is reused; the run imports and computes everything for its own goal.
- **Yes:** capture the analyses to reuse at `analyze.reuse`, with the request
  [SKILL.md](../SKILL.md) states: one or more analysis goals, in one or more communities. What may
  be reused is the set `/symposium goal-chooser graph --skill symposium-metabolomics --call-site
  analyze.reuse` gives: the chosen analyses' graphs.

With reuse, analyze reads that set before it fetches or computes anything, by iterating over it,
as Symposium sets out for reading an input set, and reuses what holds. Where the set holds no
analysis of this task, say so: nothing can be reused, there is no reuse table, and the run imports
and computes everything; `reuse` stays `"goals"`.

| Thing | The same when | Then |
|---|---|---|
| an input from GNPS2 | the same task and file, and the bytes fetched have the digest the import records | publish a link-back copy of the import |
| an input from GNPS2 whose bytes have changed | the same task and file, another digest | a new import that names the earlier one |
| an input the user supplied | the same digest | publish a link-back copy of the import; the file is stored once |
| a stage of the analysis | the same inputs, and its recorded procedure makes the decisions this run would make | publish a link-back copy of its Analysis and its outputs |

**What is reused is published as a link-back copy, under its own topic**, whether it is in the
library or in another community: an import as `input_<key>`, a stage as `analysis_<stage>` and
its outputs as `data_<stage>`, each serving this run's goal, so the analysis's graph holds every
stage it rests on, and an interpretation reads a reused stage as any other. Each copy holds its
source's content word for word, copied by script and compared with the source before it is
submitted; each file it cites is fetched and stored under the copy's own name ([RECORD.md](RECORD.md),
"Names"); its `produced_by` and `inputs` name this run's copies; and it links back to its source
as [RECORD.md](RECORD.md), "Pointers", sets out. A stage is reused with what it rests on: its
imports and the earlier stages it takes as inputs are reused too, so each copy's links name
copies.

**The reuse table**, built only from that set, never from a scan of the library. Where the set
holds an analysis of this task, show at intake
each stage, the artifact already there, whether this run reuses it or redoes it, and why. The
stages that do not turn on the question — quality control, internal standards, feature merges,
batch correction, detection rate, the molecular network, compound classes — are reused where
their decisions still hold. The stages that do — group-aware filtering, the statistics for this
comparison, covariates, sensitivity — are run for this question, taking the reused outputs as
inputs. For each stage it reuses, the table shows the decisions that stage's procedure records
(its block of [ANALYZE.md, "What Each Stage Records"](ANALYZE.md#14-what-each-stage-records)),
such as the batch correction chosen; approving the table approves those decisions, and they are
not asked again. A stage whose decisions the user would make otherwise is redone, and so is each
stage that takes its outputs as inputs. A stage and what it rests on are reused from one goal:
where several chosen goals hold a stage, the table names the goal it comes from. The user approves
or changes the table before any work starts.

**What this cannot catch.** With reuse, two members publishing at one moment can each leave an
artifact for one thing. Where you find such a pair, copy the earlier, and name the pair in the
report.

## Where analyze stops and asks

1. **"Reuse existing data?"**, and with yes, the analyses to reuse, captured at `analyze.reuse`; then **the reuse table**, where that set holds an analysis of this task.
2. **Each decision the analysis turns on**, gathered into as few stops as the analysis allows,
   each with a recommendation, the alternatives and what each would change.
3. **The removed-feature review and the technical follow-ups**
   ([ANALYZE.md, "Post-Analysis Review of Filtered-Out Features"](ANALYZE.md#15-post-analysis-review-of-filtered-out-features)
   and [ANALYZE.md, "Recommended next steps"](ANALYZE.md#172-recommended-next-steps)): the features flagged as possibly removed in error, and the follow-ups
   recommended. Read "Post-Analysis Review of Filtered-Out Features" in full before the review
   is computed. The flagged list holds exactly what its flag rules select, and the review's
   procedure states those rules with their cut-offs. Its summaries, the annotated features
   removed by class and the compounds expected from the study context, are published beside
   the flagged list. This is a stop of its own, after the analysis and before the draft is written;
   it is never folded into the questions that come with the draft.
4. **The draft technical report.**
5. **What leaves this machine**, before publishing: a stop of its own, after the draft is
   approved, since approving the draft is not approval to publish
   ([REPORT.md, "The order"](REPORT.md#22-the-order)).

## Carry out analyze

1. → **[GNPS2-FILES.md](GNPS2-FILES.md)** — find and fetch the task's files.
2. → **[ANALYZE.md, "Stages"](ANALYZE.md#stages)** — the analysis, stage by stage in that list's
   order, each decision put to the user with a recommendation. Read each stage's whole section
   before carrying it out, and write its artifacts to the run folder's `artifacts/`.
3. **Check the analysis is whole**: `python3 -I <skill>/scripts/check_stages.py <run folder>`
   prints `complete` before the draft report is written
   ([ANALYZE.md, "Stages"](ANALYZE.md#stages)).
4. → **[REPORT.md](REPORT.md)** — the technical report, and how the mode concludes.
