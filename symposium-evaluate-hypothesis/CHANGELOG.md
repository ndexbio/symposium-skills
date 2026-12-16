# Changelog — symposium-evaluate-hypothesis

Versions follow [semver](https://semver.org). The release tag is `symposium-evaluate-hypothesis-v<version>`, and it
is where the version lives: the build stamps it into the zip's name and into the skill's
frontmatter, as `metadata.version`. The repository's
[README](../README.md#building-and-releasing) has the release steps.


## 0.3.0 — 2026-12-02

Needs Symposium Skill 0.4.3, with its `run`, `goal-chooser` (with `graph`) and `publishing`
commands, its goal isolation levels, a skill's own types registered with `publishing start
--role-types`, a goal chooser that lists goals of any skill, and `publishing start
--size-classes` with `reference/SIZING.md`.

### Added

- **Each call site states its goal isolation level**, Symposium's: `hyp_eval.corpus` and
  `hyp_eval.prior` at Sealed Read, `hyp_eval.output` at Sealed Read and Captured Publish. The
  skill's own restatements of isolation give way to them; what stays is its method: the agent's
  recall adds nothing, and no earlier evaluation is read before the claim set is preregistered.
- **The corpus and the prior evaluation are read by iterating** over the set `goal-chooser graph`
  gives, in batches, as Symposium sets out for reading an input set, so every source is weighed
  without the whole corpus in context at once.
- **The corpus is read with one command**, `goal-chooser graph --call-site hyp_eval.corpus`, which
  syncs each corpus community and gives the corpus as one set, each artifact tagged with its
  community; the index is built from it. The earlier evaluation, where one is chosen, is read the
  same way at `hyp_eval.prior`, once the claim set is accepted; a pointer to one of its artifacts
  names its community and goal.
- **The similar-evaluation stop lists earlier evaluations by name and properties only**, and opens
  none of their work; "Build on it" captures the chosen one at `hyp_eval.prior`. Step 4 syncs and,
  on resuming, reads only the run's own goal's artifacts.

- **A goal anchors each evaluation.** Each run opens a `ResearchGoal`, by the Lead, holding the
  hypothesis, marked with `skill`, `mode: hyp_eval` and `short_name`, and naming the corpus goals
  in `corpus_sources` and an earlier evaluation it builds on in `prior_evaluation`; every other
  artifact serves it alone and carries the goal short name in its name.
- **`reference/RECORD.md`** fixes what an evaluation publishes: each artifact's type, member,
  publishing role and topic; the claim set as a `ClaimSet`, a type of this skill's own; the
  appraisal published as an `Analysis` and its `items`; the verdict's properties and `decisions`;
  the proposed tests' tables; and pointers, moved here from the process document.
- **A known-answer control** for the rehearsal: `rehearsal/known-answer.json`, a hypothesis the
  literature settles, with its anchors and its settled answer, refuted.
- **`make test`** runs the skill's offline checks in `tests/test_skill.py`: what `SKILL.md` and
  `reference/` state about the run, the goal chooser's three requests and the record.
- **What a run publishes is sized.** `reference/size_classes.json` classes each artifact's
  properties under the rules of Symposium's `reference/SIZING.md`, and `publishing start` is
  given it with `--size-classes`. What a Ground cites — the claim set, the pointers, the verdict —
  stays embedded, and one over the embedding policy's review size is refused, to be narrowed; the
  appraised items, a proposed-tests table or the report's text over its limit is held as a file
  in the community's `files` collection and cited from a `<part>_download` Content. A claim's
  rationale links the appraised items as a whole, `@<data_appraisal>`, naming the item ids it
  weighs, whether or not the table moved.
- **The report has a summary** of at most 3 KB, written by the Adjudicator with it
  (EVAL-REPORT.md, "Its summary") as a file beside the report's artifact file
  (`<artifact name>.summary.md`), never a property; it becomes the artifact's `text` where the
  report's text is held as a file, and nothing else of an artifact changes when it is published.

### Changed

- **A corpus gap stays one even where the corpus records its retraction** (HYP-EVAL.md, Phase 6):
  retraction and correction qualify an item and are not evidence, so a source held as a citation
  alone yields no item and no pointer, and a claim that turns on its recorded retraction is *not
  tested*, with the gap type *corpus gap*.
- **The rehearsal checks structure only** (REHEARSAL.md, "How a run is judged"): each planned
  step finished, its outputs and records exist and are well formed, and the skill's own rules
  hold; never what the evaluation concludes. E15 (the known answer) is removed, with
  `rehearsal/known-answer.json` and `check_run.py --known-answer`; the MMR hypothesis stays, as
  the control hypothesis, run for its structure.
- **The rehearsal's verdict is mechanical, with no interim tier and no analysis agent**: E13 for
  validity, and every check of each planned run decides (E1 for the corpus run, E2 to E13 and
  E16 for the evaluation); a row no check wrote fails, and a hard stop fails the rehearsal and is
  named. A failure is traced to its root cause outside the rehearsal.
- **RECORD.md says what a run reads while it builds the record**: its input set, the composite
  graph `goal-chooser graph` gives for the goals the user chose at `hyp_eval.corpus`, and its own goal's
  artifacts in its run folder; of a record copy, only the files the graph names, never the
  folder listed or searched, an example's form included.
- **Rehearsal:** the relay answers in `answers.md`'s own words, from "Every run" and the section
  for the run's kind with the run's facts filled in and the conversation so far, checked in code
  and logged as RELAY DRIFT where it strays; approval is read from the answer's words in code, and
  the relay no longer stops a run; the relay and the analysis agent run with project settings only
  and no MCP server; the verdict is
  decided by tier (validity E13; final result E15, E10, E12; the rest interim).

- **The tier is fixed for a study of the claim's own readout** (HYP-EVAL.md, "Tier"): an item
  that measures the readout the claim names, in its context, comparing with and without the cause,
  is *establishing*, by experiment or by observation, a cohort, a case-control study or a
  meta-analysis of them included; *supporting only* is an association with another readout or a
  proxy, another context, or an assertion without a comparison.
- **The rehearsal judges what a run produced, not how it was worded or run.** E16 takes the
  corpus read from the record `goal-chooser graph` leaves in the run's folder, not from command
  text; E15 counts the relationship claim reached by any item rated establishing, from whatever
  source the corpus holds, accepts it decided on supporting evidence only, requires each item
  drawn from a fixture cohort to be rated establishing, and matches the fixture's sources by DOI or
  PubMed ID; E10 accepts an
  outcome other than the rule's where the report says rule and judgment disagree and why; E9 reads
  a pointer's content under the corpus artifact's own property names, finds every passage a Ground
  quotes from a pointer in its corpus artifact, and reads a corpus link and its code-span name
  alike; E3 reads only the sentences that answer the earlier-evaluation stop;
  what cannot be read or fetched is noted, never failed; and the relay names every community it
  chooses, its yes-or-no answers read by their meaning.
- **The rehearsal ends a run once the user has told it to stop.** The relay marks an answer that
  tells the session to stop, and the step ends when the session has replied to it.
- **A community the run founds gets the admin the user names.** The admin handle is asked
  together with the community's name, before anything is founded (`SKILL.md`, "The admin handle").
- **The skill's tests, in `tests/test_skill.py`, read only the skill's own files; the rehearsal's
  checker uses Symposium through its `/symposium` commands** (`goal-chooser response`, `graph`),
  the command named by `SYMPOSIUM`.
- **The rehearsal runs from one unattended script, judged at the skill's milestones.**
  `rehearsal/driver/rehearse.sh`, with no arguments, deletes every earlier rehearsal's run folders,
  then runs the known-answer control's corpus run and its evaluation, each to its end (with
  `--library <community>/<goal>` naming an existing corpus goal, the evaluation alone), each a new
  goal in a reserved community on the local data server, `rh_hyp_corpus` and `rh_hyp_eval`,
  founded by the preflight the first time and found after, the short name carrying the
  rehearsal's name; the evaluation reads the corpus run's own goal, from its `publishing.json`;
  one rehearsal of curate-data or evaluate-hypothesis runs at a time, under a lock; the run's
  artifacts are those its goal's graph owns, and E16 checks the corpus was read with
  `goal-chooser graph` and that every artifact cites only the run's own goal; it prints each
  prompt it sends; each stop is relayed from
  `answers.md` by `answer.py`, a question it does not list marked `UNLISTED`. Only four hard stops
  end it early (`rehearsal/watch.py`): the session's
  memory, the spend ceiling, a write Symposium reports in a community other than the step's own,
  and a session hung: no work and no background notice for 30 minutes while not waiting on a
  background shell command, decided from Claude Code's event stream (2.1.288 or later), the only
  agent the rehearsal supports; a turn whose result is written, with nothing but a gate running and
  no wake-up pending, is done, and a session that has not exited 60 seconds later is stopped with
  what it left running, the gate recognised by Symposium's standard `gate --watch` as the last
  segment of its command. Claude Code waits for a turn's background work after its reply up to `BACKGROUND_WAIT_CEILING_MS` (30 minutes by default, 10 to 60 allowed, refused by preflight otherwise), passed to it with `--settings`. When each step ends, `check_run.py` judges what the
  run produced, by meaning, at the skill's milestones; the summary lists every check, PASS, FAIL or
  NOT REACHED, gives one verdict, and on FAIL an agent's root cause and focused fix for each
  failure.
  The evaluations' first prompts take their communities as placeholders, and both skills are
  installed in the QA folder with their `make deploy-local`.
- **Every goal-chooser dialog waits on the user.** "Where this stops and asks" lets run through
  only what lies past the inputs, so `hyp_eval.prior`'s dialog, like each call site's, waits for
  the user's answer wherever its capture leaves a choice.
- **The Symposium skill's version is checked.** "Before you start" declares the minimum Symposium
  skill version, `0.4.2`, and runs `/symposium --help --check-min-version` with it; a mismatch is
  passed to the user as a warning, and the run goes on.

- **Refuted takes establishing evidence at moderate or high certainty;** a must-hold claim
  contradicted at low certainty weakens. `relation_decided` and `mechanism_decided` are JSON
  booleans, and a defect report is named for its claim. `adopted` names the Argument by its
  own address.

- **A run reads only its own communities:** the corpus goals' graphs, the eval community and an
  evaluation built on; never another community's record. The rehearsal stops a run that writes
  in another community.

- **The corpus is research goals of any skill.** The run asks which skill made them —
  `symposium-curate-data` by default, or none to list every research goal — captures them with
  Symposium's goal chooser at `hyp_eval.corpus`, and reads only their graphs.
- **The eval community is captured with the goal chooser**, at `hyp_eval.output`, and a similar
  evaluation already there stops the run: build on it, a new run under its own short name, or
  stop. An earlier evaluation to build on is confirmed at `hyp_eval.prior`.
- **Runs are kept as Symposium keeps runs**, with `/symposium run start`, in
  `~/.symposium-evaluate-hypothesis/runs/<short name>_<created>/`, for 14 days unfinished and 21
  finished.
- **Publishing goes through Symposium's `publishing` commands**: the short name, the gate and the
  `ClaimSet` type are settled before any work, the goal goes first after the roster, and every
  submission names its member.
- **Symposium is found by invoking `/symposium --help`.**
- **The integration rule weighs conflict and untested conditions** (`reference/HYP-EVAL.md`,
  phase 9): a must-hold claim *mixed* at moderate or high certainty weakens the hypothesis; a
  *refuted* outcome is as certain as the claim that refutes it, and any other outcome no more
  certain than its least certain must-hold claim, an untested one counting as very low.
- **The claim set is fixed once accepted.** The one change it takes is a criteria correction that
  lowers a diagnosticity rating, as a superseding `ClaimSet`; the verdict says whether the outcome
  would be the same under the ratings as first fixed.
- **The inputs ask first**: the corpus skill question waits for the user's answer, each dialog's
  response is the user's, a community to be created is the one the user names, it is founded only
  after its capture, with its admin alone, and the team joins after the roster is approved.
- **The similar-evaluation check applies to an existing eval community**; one the run founds holds
  no evaluation.
- **`hyp_eval.prior` runs in every run**, after the similar-evaluation check, whether or not it
  found one; no response is written without its call site's `capture` first.
- **An untested claim rests on no tier** (`tier_basis: none`), and any outcome decided on
  establishing evidence against a claim states that basis.
- **The known-answer control follows what the corpus reaches**: C1 contradicted where the corpus
  reaches it, otherwise not tested with a corpus gap named and the relation undecided.
- **The goal's `text` is the hypothesis alone**; its `description` holds the scope, the corpus
  goals as the evidence base and what a complete result is.
- **The known-answer control reads what an open corpus holds**: the outcome goes against the
  hypothesis, *refuted* or *weakened*, C1 contradicted above very low certainty, and every item drawn
  from an anchor against C1.
- **Every call site writes its response**, from the user's answer or, where `capture` leaves no
  choice, at once; what was captured is read only with `goal-chooser response`.
- **`run.json` is written as each answer is given**: `corpus_skill` the moment it is answered, and
  `status` as each stage begins.
- **A refutation states its basis**: `basis: establishing_evidence_against`, beside `evidence_for`
  and `no_establishing_against`.
- **One work is one line of evidence**: items from pointers carrying the same `identifier` share an
  independence group, and a partial pointer carries whole passages and whole rows.

- **The README stays in the repository.** The zip holds what the agent reads: `SKILL.md`,
  `reference/` and the licence. The README is documentation for people, read here before
  installing.
- **The report file takes the report's full text** from the artifact's `text`, or, where it was
  held as a file, from `upload/<report>.text_download.md`, checked against its digest, or fetched
  where it is gone; the "Record entry" then lists the summary as the artifact's `text`.
- **A corpus artifact's part held as a file is read** as Symposium's SIZING.md, "Reading", sets
  out.
- **The rehearsal reads a table or the report embedded or as a file**, the appraised items
  among them (E8, E9), and notes the size of each artifact over EMBED_REVIEW without failing on
  it.

## 0.2.1 — 2026-11-15

- **Closes by showing the whole report, from a file.** Once the gate has accepted the report, the
  run writes it out as Markdown — the report, then the rest of its entry in the record, one to
  one with the artifact — and shows that in full, with the file's full path as the last line.
- **The report file is in the run's folder**, named
  `<short name>_eval_<created>_<eval community>.md` from the report artifact's own `created`. The
  working file names it as `report_file`, and a resumed run whose report is accepted and whose
  file is missing writes it.

[Install Skill Instructions](../README.md#installing-skill)

## 0.2.0 — 2026-11-13

Needs Symposium Skill 0.3.0, which lets a command name the member it runs as.

- **Checks what the corpus can test before reading it through**: for each claim the hypothesis
  stands on, whether any source runs the contrast and reads the readout the claim names. The
  coverage stop asks the user where none does.
- **The verdict word gives the direction of the evidence and the certainty its strength**, fixed
  in the criteria. A premise the rationale stands on can be rated *must hold*.
- **Pointers reproduce what the corpus embeds, exactly**, and keep a `download` Content locating
  the original, so the gate checks every quotation. The content is copied by script and compared,
  each quotation is tested against its pointer before submission, each artifact is validated
  first, and the first of a kind is accepted before the rest are released.
- **The Skeptic judges each claim unseen** and publishes a challenge only where it disagrees. A
  defect that looking settles goes in a Message, and a diagnosticity rating the evidence
  disproved gets a criteria correction before the verdict.
- **The verdict grounds on the reading it adopts for each claim** and carries a table of final
  verdicts. A claim contradicted at very low certainty is a caveat and leaves the outcome as it
  is. The verdict states what the outcome rests on and what each untested claim leaves standing.
- **The report keeps to a budget for each part** that the agent counts before publishing.
- **Asks before taking up an earlier evaluation** of the same hypothesis in the chosen community:
  adopt it, or start separately.
- **Keeps a folder per run** under the user's home directory, so runs work from any directory,
  several go at once on one machine, and a new agent session lists the runs in flight to resume.
- **Works in parallel**: sub-agents collect, appraise, judge, challenge and publish side by side,
  each command naming the member it runs as, in layers released as the gate accepts what each
  cites. A gate watches for the whole run under the community admin or a gate-keeper.
- **The release zip is `symposium-evaluate-hypothesis_skill-<version>.zip`** and holds one folder
  in the Agent Skills format, with this skill's README and licence inside it. The skill's
  frontmatter holds the Agent Skills fields: `license`, and its version under `metadata`.

[Install Skill Instructions](../README.md#installing-skill)

## 0.1.0 — 2026-11-12

The first release. A prose skill: one hypothesis and a corpus community in, an evaluation in a
second Symposium community record out.

- **Takes three inputs**: a hypothesis stated `If [Cause], then [Effect], because [Rationale]`; a
  corpus community and a handle that reads it; and an eval community, chosen from the ones the
  user administers or founded new on a local or remote data server.
- **Stands up a team of six members**, one per scientific role — Lead, Methodologist, Librarian,
  Analyst, Skeptic, Adjudicator — each publishing under one of Symposium's publishing roles, with
  the community admin running the gate.
- **Reads the corpus from the session's own copy of the record**, indexed once, and takes as
  evidence what that record embeds.
- **Cites the corpus through pointers**: an artifact in the eval community whose `download`
  Content locates the corpus artifact, carrying the passage or cells a verdict turns on.
- **Fixes the judgment before the evidence**: typed claims with importance and diagnosticity,
  named rivals with the observation that separates each, a four-question audit, and the scales
  and integration rule, all published before anything is read.
- **Collects and appraises in parallel**, with sub-agents that read and draft while the one agent
  holding the session publishes, in layers, with the gate between.
- **Judges each claim** in an Argument, behind a testability gate, and has a Skeptic challenge
  each one from the evidence alone.
- **Integrates by an ordered rule** into *stands*, *weakened* or *refuted*, with coverage and two
  verdicts: whether the cause–effect relation is decided, and whether the mechanism is.
- **Says what would settle the open points**, proposing a test only where it is targeted,
  diagnostic, feasible and decision-bearing, and abstaining with a reason otherwise.
- **Ends in one report**, a header and eight sections, the same shape for every hypothesis.
- **Keeps one working file per run**, at `.symposium-evaluate-hypothesis/run.json` in the directory
  the session is started in, so separate directories run side by side on one machine.
- **Stops for the user three times**, each as a review display with its choices: the roster, the
  claim set and criteria, and corpus coverage.

Requires the [Symposium skill](https://github.com/ndexbio/symposium/releases) installed alongside
it, and a corpus community such as [`symposium-curate-data`](../symposium-curate-data/README.md)
publishes.
