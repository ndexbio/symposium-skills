---
name: symposium-metabolomics
description: Analyze an untargeted LC-MS/MS metabolomics study from a GNPS2 Everything Bagel (feature-based molecular networking) task and publish the analysis into a Symposium library community, or interpret one or more analyses held in library communities biologically and publish the findings into any Symposium community the user chooses, the library itself included. Analyze fetches the task's feature table, spectra, annotations and molecular network, runs quality control, filtering, normalization, statistics, detection-rate and network analysis, and publishes inputs, analyses, result tables and a technical report. Interpret reads those analyses, evaluates every emerging pattern, forms and challenges biological hypotheses against the literature, and publishes findings as Arguments with a report. Query answers questions about analyses and interpretations this skill has already published in Symposium communities, from the record alone, without running either. Use for: analyze a GNPS2 task, metabolomics preliminary analysis, feature table to statistics, FBMN analysis in Symposium, interpret a metabolomics analysis, biological interpretation of metabolomics results, metabolomics hypotheses, what does this metabolomics analysis mean, what did the metabolomics analysis or interpretation in a community find, questions about published metabolomics results, resume or continue a metabolomics analysis, interpretation or query run.
license: MIT
metadata:
  author: "UC San Diego Trey Ideker Lab"
  version: "0.0.0-dev"
---

# Metabolomics in a Symposium community

**Your first text is one line, written from the request alone:
`Starting analyze: task <task ID> into <community>`,
`Starting interpret: <analyses> into <community>` or
`Starting query: <the question in brief>`.
Where a part is not given yet, write `not chosen yet`. Write it before any tool call — before
opening another file or running anything. Where a tool call has already come first, write it
before the next one.**
[Which mode a request starts](#which-mode-a-request-starts) says how to choose.

Three modes. **Analyze** takes one GNPS2 Everything Bagel task and a question, and leaves in a
**library community** the task's inputs, every analysis run on them, the result tables and a
technical report. **Interpret** takes one or more analyses libraries hold, and leaves in an
**interpretation community** the biological findings they support, as Arguments, with a report.
**Query** answers a question about what either has published, from the record, and leaves
nothing behind.

Each analyze or interpret run opens a goal of its own and publishes only for it, so any
community can hold runs of either mode side by side; the library and the interpretation
community may be one community.

This document holds what the modes share. Each mode's own document holds the rest:
[reference/ANALYZE-MODE.md](reference/ANALYZE-MODE.md),
[reference/INTERPRET-MODE.md](reference/INTERPRET-MODE.md) and
[reference/QUERY-MODE.md](reference/QUERY-MODE.md). The science is in
[reference/GNPS2-FILES.md](reference/GNPS2-FILES.md), [reference/ANALYZE.md](reference/ANALYZE.md),
[reference/INTERPRET.md](reference/INTERPRET.md) and [reference/REPORT.md](reference/REPORT.md);
what each mode publishes, and under which names, is in [reference/RECORD.md](reference/RECORD.md).

## Terms

These documents share this vocabulary. It is fixed here.

| Term | Means |
|---|---|
| **task** | one GNPS2 Everything Bagel job, named by its task ID and host |
| **feature** | one row of the task's quantification table: an m/z, a retention time and an area per sample |
| **question** | what the user wants to know from the study, in their own words |
| **mode** | analyze, interpret or query |
| **run** | one mode's work on one question, kept as Symposium sets out for a run ([The run, and its working file](#the-run-and-its-working-file)); an analyze or interpret run publishes, a query run only reads |
| **goal** | the ResearchGoal an analyze or interpret run opens; this skill's goals carry `skill`, `mode` and `short_name` ([reference/RECORD.md](reference/RECORD.md)) |
| **call site** | a point where a mode captures communities and goals with Symposium's goal chooser ([Finding this skill's work in a community](#finding-this-skills-work-in-a-community)) |
| **graph** | a goal and the artifacts that belong to it, as Symposium defines it ([Finding this skill's work in a community](#finding-this-skills-work-in-a-community)) |
| **library community** | a community that holds an analysis; any community holding an `analyze` goal is one |
| **interpretation community** | the community an interpret run publishes into, chosen by the user: any community, a library included, or a new one |
| **literature communities** | the communities, or interpretations within them, whose literature an interpret run uses as a cache ([reference/INTERPRET-MODE.md](reference/INTERPRET-MODE.md)) |
| **stage** | one step of the analysis that ends in something published: quality control, filtering, normalization, statistics and so on |
| **pattern** | a set of features that move together with the comparison, evaluated as one thing |
| **finding** | a pattern or hypothesis the user chose to pursue, published as an Argument or a conjecture |
| **pointer** | a copy, in the run's own community, of content held in another community, with a link back ([reference/RECORD.md](reference/RECORD.md), "Pointers") |
| **draft** | a mode's results and report as they stand in the run's folder, before the user approves them |
| **reuse table** | at analyze's intake, where the user chose to reuse: each stage, what the reuse set holds for it, and whether this run reuses or redoes it |
| **address** | a Symposium artifact reference, written `@name` |

## Which mode a request starts

Choose the mode from what the user asked for and supplied, and start nothing silently.

| The user | Mode |
|---|---|
| gives a GNPS2 task and asks for it to be processed, analysed or checked | analyze |
| asks what an analysis means, for hypotheses, or for interpretation, naming or implying an analysis a library already holds | interpret |
| gives a task and asks a biological question in one request | analyze, and stop when it closes |
| asks a question about what an analysis or an interpretation already in a community found or holds, without asking for new work | query |
| asks to resume or continue a run, for example "resume the metabolomics skill", "continue my surgery analysis" or "carry on publishing" | the run's own mode: list the runs with `/symposium run list --skill symposium-metabolomics`, take the one named or ask which, run `/symposium run resume --skill symposium-metabolomics --run <folder>`, then carry on from its `run.json` `status` and, for analyze or interpret, `/symposium publishing status --skill symposium-metabolomics` |
| says none of these clearly | ask, with a list: each free run to resume, a new analysis, a new interpretation, a question about published work |

**Query answers from the record and starts nothing.** It reasons over only the data it finds in
the communities and goals the user chooses, and publishes nothing. Where a question
needs new work, it says which mode would do it and offers it.

**Analyze never starts interpret.** Its closing message says interpretation is
available. Interpret starts when the user asks for it, in this session or a later one; asked in
the session that ran the analysis, it begins a new run with the library already known. An
analysis still in draft is in no record, so there is nothing to interpret until its user has
approved it.

## Finding this skill's work in a community

Every mode reads a record the same way, and the rules are Symposium's: its account of goals and
their graphs defines which artifacts belong to a goal, and lists goals and gives graphs from a
synced copy of the record. Read it; nothing of it is restated here. This skill adds only what is
its own:

- **This skill's goals** are the ResearchGoals whose `skill` is `symposium-metabolomics`, each
  with its `mode`: `analyze` or `interpret`. Have Symposium list a community's goals filtered by
  those two properties; a goal without them is not this skill's work.
- **The data a mode may use** is the set `/symposium goal-chooser graph --skill
  symposium-metabolomics --call-site <call site>` gives for the mode's read call sites, narrowed
  to one artifact type where a mode says so. Each call site below states its goal isolation level,
  Symposium's, by name; what each level allows is Symposium's and is not restated here.
- **How a cited artifact was made** — its producer and inputs — is asked of Symposium only for
  that one artifact, when the work needs it.

**Choosing communities and goals.** Every community and goal a mode needs is captured with
Symposium's goal chooser, at one of the call sites below. The goal chooser is the only way a mode
finds a community or goal: list no community's goals yourself. The call site runs in the run's folder, so `run start` has succeeded
first. Every call site runs `goal-chooser capture`, also where the user's prompt already names all
it asks; only the dialog that follows capture writes a response. At a call site the mode writes the call
site's request, as given below with `user_provided` holding what the user's prompt names, to
`goal_chooser.<call site>.request.json` in the run's folder; runs `/symposium goal-chooser capture
--skill symposium-metabolomics --call-site <call site>`; and reads what was captured, wherever it
needs it, with `/symposium goal-chooser response --skill symposium-metabolomics --call-site <call
site>`. What each mode does with what was captured is in its own document. Say which community and
goal each thing found comes from.

`analyze.output` — the library the analysis publishes to. Its levels follow analyze's answer to
"Reuse existing data?" ([reference/ANALYZE-MODE.md](reference/ANALYZE-MODE.md)): no reuse,
**Open Read** and **Bounded Publish**; reuse of chosen analyses, **Open Read** and **Captured
Publish**.

```json
{"call_site": "analyze.output", "purpose": "the library community the analysis publishes to",
 "skill": "symposium-metabolomics", "access": "publish", "communities": "exactly_one",
 "new_community": true, "goals_per_community": "none"}
```

`analyze.reuse` — the analyses whose work analyze may reuse, only after "yes" to reuse. It runs
at **Open Read**, with the request below. Any community this machine reads may be chosen, the
library included, and any goal in it but the run's own:

```json
{"call_site": "analyze.reuse", "purpose": "the analyses whose work this run may reuse",
 "skill": "symposium-metabolomics", "goal_filter": {"mode": "analyze"}, "access": "read",
 "communities": "one_or_more", "new_community": false, "goals_per_community": "one_or_more"}
```

`interpret.analyses` — the analyses an interpretation reads, at **Open Read**, fixed:

```json
{"call_site": "interpret.analyses", "purpose": "the analyses to interpret",
 "skill": "symposium-metabolomics", "goal_filter": {"mode": "analyze"}, "access": "read",
 "communities": "one_or_more", "new_community": false, "goals_per_community": "one_or_more",
 "when_no_matching_goals": "another community, or a new analyze run"}
```

`interpret.output` — the community the interpretation publishes to, at **Open Read** with
**Captured Publish**, or **Unbounded Publish** where literature communities are taken whole
([reference/INTERPRET-MODE.md](reference/INTERPRET-MODE.md)):

```json
{"call_site": "interpret.output", "purpose": "the community the interpretation publishes to",
 "skill": "symposium-metabolomics", "access": "publish", "communities": "exactly_one",
 "new_community": true, "goals_per_community": "none"}
```

`interpret.literature` — the literature communities, only after "yes" to reusing published
literature, at **Open Read**, with `preset_communities` holding the community `interpret.output`
captured:

```json
{"call_site": "interpret.literature", "purpose": "the literature communities used as a cache",
 "skill": "symposium-metabolomics", "goal_filter": {"mode": "interpret"}, "access": "read",
 "communities": "zero_or_more", "new_community": false, "goals_per_community": "zero_or_more",
 "preset_communities": ["<the community interpret.output captured>"]}
```

`query.analyses` and `query.interpretations` — a query's sources, each at **Sealed Read**:

```json
{"call_site": "query.analyses", "purpose": "the analyses the question draws on",
 "skill": "symposium-metabolomics", "goal_filter": {"mode": "analyze"}, "access": "read",
 "communities": "zero_or_more", "new_community": false, "goals_per_community": "zero_or_more"}
```

```json
{"call_site": "query.interpretations", "purpose": "the interpretations the question draws on",
 "skill": "symposium-metabolomics", "goal_filter": {"mode": "interpret"}, "access": "read",
 "communities": "zero_or_more", "new_community": false, "goals_per_community": "zero_or_more"}
```

## One goal per run

An analyze or interpret run publishes through Symposium's `publishing` commands, which hold its
one community and its one goal, the gate, and every submission. In this skill's terms: where a run
shows that another run's work is wrong, the correction is this run's own finding, and its report
names the artifact it corrects.

## A run is new, or it is said to exist already

Before any work, once the goal chooser has captured the community the run publishes to, have
Symposium list that community's goals of the run's mode — their names and properties, and nothing
of their work — and compare the run asked for with them:

| Mode | A similar run exists when a goal there has |
|---|---|
| analyze | the same `task`, and a question that asks the same thing, judged by its meaning, not its wording |
| interpret | the same set of analyses in `analysis_sources`, and a question that asks the same thing, judged the same way |
| either | the same `short_name`, the goal short name ([reference/RECORD.md](reference/RECORD.md)) |

Where one does, stop before anything else and say so: a similar run exists — its short name, its
question and the date it was accepted, from its goal's properties; its work is not opened — and
this skill does not run a mode again over an existing goal. Offer:

1. **Ask about it** instead, as a query, which captures it and reads its report.
2. **A new run, under a short name of its own.** Suggest one. Say what would make it different —
   another question, other decisions — and that this run cites none of that run's work unless
   it is chosen for reuse.
3. **Stop.**

Resuming the run's own goal after an interruption is the same run.

## The run, and its working file

Every mode keeps a run as Symposium's `RUNS.md` sets out, with its `run` commands; an analyze or
interpret run also publishes through Symposium's `publishing` commands. What is this skill's own:

- **What its runs are about**, from which each run's short name is drawn: for analyze, the study
  and the question; for interpret, the analyses and the question; for a query, the question. A
  run is one mode.
- **Starting a run.** When a mode is about to start a new run, draw the short name from the
  user's prompt and run `/symposium run start --skill symposium-metabolomics --short-name
  <short_name> --retain-unfinished 14 --retain-finished 21`. The short name is lowercase letters
  and digits joined by underscores; where `run start` refuses one, correct it and run it again.
  At every later sitting of the run,
  run the same command with the same short name before anything else.
- **`run.json` holds**, beyond the fields `RUNS.md` sets out, these fields by these names and
  types, which [scripts/check_stages.py](scripts/check_stages.py) checks before the analyze draft:
  `mode`, exactly `"analyze"`, `"interpret"` or `"query"`; for analyze, `task`, an object
  `{"id": "<task ID>", "host": "<host>"}`; `question`, the question as a string, verbatim; and for
  analyze, `reuse`, exactly `"none"` or `"goals"` — what `analyze.reuse` captured
  stays in its response file, `goal_chooser.analyze.reuse.response.json`, and nowhere else. It also
  holds every intake answer, with each file the user supplied named by its full path, and every decision the user made, each with what it
  decides; for analyze, the reuse table as approved; for interpret, its `analysis_sources`, its answer to
  reusing published literature, and `literature_sources`, and the patterns with their state; the time the user approved the draft,
  in UTC, as `draft_approved_at`, written before anything else is done on that approval; every stop
  the memory guard made, as `memory_guard_stops` ([On scripts](#on-scripts)); for interpret, the
  items the user parked, as `parked`; and, once it is built, the report file's full path as
  `report_pdf`, and for interpret the full report file's as `full_report_pdf`. Its `status` is
  one of `intake`, `analysis`, `draft`, `publishing`, `closed`.
- **`publishing.json`** is written by Symposium's `publishing` commands; the skill reads it with
  `/symposium publishing status --skill symposium-metabolomics`.
- **The run's folder holds** its goal-chooser files, fetched copies, the tables, figures and code
  as they are worked, the draft report, and the report file, until the mode closes; then it keeps
  `run.json`, `publishing.json`, the goal-chooser files and the report file
  ([reference/REPORT.md](reference/REPORT.md), "How a Mode Concludes").
- **A finished run** is one whose report file is built; `/symposium run finish` marks it.
  Choosing it gives its report file's path (both, for interpret). A query run is finished once its answer is given.

Record each answer the user gives once, and reuse it. Ask nothing twice.

## Before you start

**Minimum Symposium skill version (`min_symposium_skill_ver`):** `0.4.3`

**Symposium is a skill, found by invoking it.** Run `/symposium --help --check-min-version
<min_symposium_skill_ver>` first, with the value on the line above. Symposium is installed as a
skill of the user's or the project's, not a command on the path, so a search of the path or of this
project's skills folder does not find it. Only where `/symposium --help` cannot run is the
**Symposium skill** missing; it is required. Say so, and point the user at
**https://github.com/ndexbio/symposium/releases** to install it alongside this one.

**Symposium checks its own version, as a warning only.** Its output's `version_check.statement`
begins `Version success` or `Version mismatch`, the two outcomes it gives. On `Version mismatch`,
give the user the statement as a warning and go on. On `Version success`, or where the output
carries neither statement, go on.

**The Symposium in place has to have the `run`, `goal-chooser` (with `graph`) and `publishing`
commands, with `publishing start --size-classes`, and document goals, their graphs, the goal
isolation levels and sizing what a run publishes.** `/symposium --help` lists its commands, and its own routing of what to read
says what it documents. Where either is missing, tell the user to update it from the same releases
page before going on.

**Python: the skill runs Python in its own environment**, built from `requirements.lock.txt`.
The host needs only Python 3.12 or later with its venv module, and access to PyPI the first time.
For analyze and interpret, before `run start`, run `python3 -I <skill>/scripts/runtime.py` as a
step of its own. The first time on a machine it takes a few minutes, so run it in the foreground
with a long timeout, or as your own tracked background task. It prints the environment's Python as
`{"python": "<path>"}`. Where it reports an error, give the user its report word for word and
stop. A query needs only the Symposium skill.

**Then run `/symposium run start …`** ([The run, and its working file](#the-run-and-its-working-file))
before you fetch or write anything.

**Network access to gnps2.org**, for analyze.
[reference/GNPS2-FILES.md](reference/GNPS2-FILES.md) says how to test it and what to do where
it is refused.

## How this work reaches Symposium

A community defines how work becomes artifacts — completely, in its own documents. Naming its
concepts here makes this skill legible; it stands in for none of that reading.

**1. Say what you are doing, and let the community's documents answer.** You are acting as a
**Member of a community**, **publishing artifacts into its record**, each under one
**publishing role**:

| Publishing role | For |
|---|---|
| `principal` | the goal: its `text` the question the run serves, in the user's words and nothing else; its scope in its `description` |
| `importer` | each input brought in from GNPS2 or from the user; each literature source; each pointer |
| `analyst` | each stage of the analysis, and each table it produces |
| `researcher` | each finding argued from the tables, and the analyses a hypothesis calls for |
| `hypothesize` | a hypothesis offered before the evidence is in |
| `scout` | the report |

**2. Read, before building anything:** the **operating instructions for a Member**; the
**charter of each publishing role** the mode uses; the **standing policies** on where a result
lives, on what is embedded and what is held as a file, on what a rendering may change on the
way in, and on how Members write for one another; and the community's account of **the
canonical form of an artifact**. Follow every onward reference they make.

**3. Check you arrived.** Before you build, say in your own words:

| What you must be able to say | Which means you reached |
|---|---|
| what an Artifact, an Assertion, a Ground and an Assumption are; how one artifact addresses another; why an artifact cites only what is already accepted | the specification |
| what `import_method` has to state; how content held outside the record is described and cited; what an inventory is and is not | the importer's charter and the canonical form |
| why an Analysis is published before its outputs; what `procedure` and `inputs` hold; why a number computed belongs in an artifact | the analyst's charter and the results policy |
| what is embedded, what is held as a file, at what size, and how a figure is held | the embedding policy |
| what a researcher may and may not ground on; what a verdict, a scope and a purpose hold | the researcher's charter |
| what a conjecture is published as, and what it must state | the hypothesizer's charter |
| what a survey may say, and why it grounds nothing | the scout's charter |
| what a goal is, and why nothing may ground on it | the principal's charter |

Where you cannot say one of them, you have read too little: go back and find what covers it.
None of it is restated here, and where this skill and the community's own documents disagree,
**the community's documents are right.**

**4. Sync; on resuming, read only this goal's own artifacts**, as
[Finding this skill's work in a community](#finding-this-skills-work-in-a-community) sets out. A
record is append-only, so what this run already published is cited by address and never published
again.

## A mode works in its folder, and publishes on approval

A record keeps everything it accepts, and a user who sees a result usually wants it changed. So
a mode keeps its work out of the record until the user has approved it.

1. **Work in the run's folder.** Inputs fetched, tables, figures, code, the draft report.
   Record each decision in the working file as it is made.
2. **Offer the draft report by its file's path**, and stop: the draft is a file in the run's
   folder, never put in the conversation ([reference/REPORT.md](reference/REPORT.md), "Draft, then
   publish"). The user revises as often as they like. Every revision is made in that file and
   offered the same way.
3. **Confirm what leaves this machine**, as a stop of its own after the draft is approved, before
   storing or publishing anything; approving the draft is not approval to publish: the question as
   it will be published, word for word, since it may hold paths and names; never offer a reworded
   version of it; and each file the user supplied that will be stored with the community, since it
   may describe study subjects. Where the question holds a credential, stop and ask. The stop asks
   for the user's yes to publish, and only that yes approves publishing: an answer given before it,
   about the question or a file, is shown here as it stands, not taken as the yes.
4. **On the user's yes to step 3, publish** what the user approved. A correction found after approval is shown
   to the user and approved before it is published. Publish through Symposium's `publishing` commands, as the publishing member
   (the handle of the session the mode's output call site captured), each artifact with
   `/symposium publishing publish --skill symposium-metabolomics --publisher-handle <handle>
   [--role <role>] <artifact.json>`. First activate the step `open_goal`: the gate is started where
   it runs on this host, and the goal is submitted and accepted. Then, at `ready`, publish in the
   order the addresses require: the inputs; each Analysis, then its outputs; then what stands on
   them; the report last. Validate each before submitting it. Send the first of a kind alone, and
   release the rest of that kind once it is accepted. Nothing is published before approval.
5. **A change asked for after approval** is a new artifact that supersedes the one it corrects,
   with what changed and why, published the same way, and the mode closes again.

**What each mode publishes, and under which names**, is fixed in
[reference/RECORD.md](reference/RECORD.md): the goal and the properties that identify the run,
every artifact's topic, the tables inside each and the columns they always hold. Publish exactly
that shape.

**Where each thing is kept** follows from what Symposium's documents say of embedding and of
files. In this skill's terms:

- **An input held at gnps2.org is cited there.** Its import carries the location it was fetched
  from, and states the task, the file, the date, the size and the digest computed on fetch.
- **An input the user supplied, which has no location of its own, is stored with the
  community** and cited from its import.
- **An input fetched and not used is not imported.**
- **A stage's decisions are its Analysis's procedure**: the method, the parameters, the
  rationale, what went in and what came out, what was removed, what the user decided and what
  was recommended.
- **A table is a stage's output.** One a reader can read is embedded. A larger one is described
  and held as a file; analyze cannot know which of its rows a later finding will turn on, so it
  embeds none. How large is too large, and how a part becomes a file, is Symposium's
  `reference/SIZING.md`, which `publishing publish` applies with this skill's
  [reference/size_classes.json](reference/size_classes.json).
- **A figure** is held beside the table it plots, with a line saying how to read it that states
  no result.
- **A schematic plots no values**, so it has no table to sit beside. An interpretation
  schematic is held as an image beside the finding it illustrates, and the overview schematic
  beside the report, each with a line saying how to read it. It shows a reading of the
  evidence; nobody argues from it.
- **Code that ran** is held as a file and cited from the Analysis whose procedure it carried
  out.
- **A file stored with a community carries the goal short name in its own name.**
- **A request to someone who is not at this terminal** — a file only they have — is a Message
  to them, in the community the run publishes to.

## When a mode is done

The report is published last, as an artifact. Once the gate has accepted it, build the report
file from the accepted artifact, as a PDF, in the run's folder, and run `/symposium publishing
finish --skill symposium-metabolomics --publisher-handle <handle>`, which checks the run's goal
and closes its publishing. Close the mode with the closing message, whose last line is the report
file's full path; no report's text is put in the conversation.
[reference/REPORT.md](reference/REPORT.md) fixes the report's skeleton, the file's name and the
closing message. Analyze's closing message says, before that last line, that interpretation is
available.

**If the gate refuses**, report what the gate said, and stop there. What to change is the user's
decision.

Every stop ends by saying what is needed from the user: the recommendations, and the questions.

## Carry out the mode

- **Analyze** → [reference/ANALYZE-MODE.md](reference/ANALYZE-MODE.md): what it gathers, its
  reuse table, its stops, and its steps through [reference/GNPS2-FILES.md](reference/GNPS2-FILES.md),
  [reference/ANALYZE.md, "Stages"](reference/ANALYZE.md#stages) and [reference/REPORT.md](reference/REPORT.md).
- **Interpret** → [reference/INTERPRET-MODE.md](reference/INTERPRET-MODE.md): what it gathers,
  what it may read, how it cites the analyses and the literature, its stops, and its steps through
  [reference/INTERPRET-MODE.md, "Carry out interpret"](reference/INTERPRET-MODE.md#carry-out-interpret).
- **Query** → [reference/QUERY-MODE.md](reference/QUERY-MODE.md): find the data the question
  refers to, answer from it, and start nothing.

## On scripts

`<skill>` is the folder this SKILL.md is in.

The analysis is code written for the study in hand — loading the tables, filtering, fitting
models, drawing figures, building the report. Write it in the run's `code/` folder, apart from
the fetched copies in `fetched/`, pass the data's paths as arguments, and publish what ran with
the Analysis it carried out. [scripts/qcrsc.py](scripts/qcrsc.py), the batch and drift
correction, is the one analysis piece shipped, because a correction validated against a reference
implementation should not be rewritten each time; [reference/ANALYZE.md, "Batch and drift correction (QCRSC)"](reference/ANALYZE.md#310-batch-and-drift-correction-qcrsc)
says when it runs. [scripts/check_stages.py](scripts/check_stages.py) checks, before the draft
report, that every stage has written what it publishes
([reference/ANALYZE.md, "Stages"](reference/ANALYZE.md#stages)), and that `run.json` holds the
fields "The run, and its working file" fixes, by their names and types.
[scripts/closing.py](scripts/closing.py) prints the closing message after its first line, from
the working file, once it has checked the report is the mode's
([reference/REPORT.md, "The closing message"](reference/REPORT.md#24-the-closing-message)).

**Every Python command you run uses the Python that `runtime.py` prints**, inline commands
included ([Before you start](#before-you-start)). The skill's own commands, which these documents
give as `python3 -I <skill>/scripts/<script>`, run as written: `runtime.py`, `run_limited.py`,
`check_stages.py`, `check_scan.py` and `closing.py` use the standard library only. **Run every script through the memory guard**,
from the run's folder: `python3 -I <skill>/scripts/run_limited.py <script> <args…>`, never
directly. The guard runs the script with the skill's environment's Python, and stops it, with all
its workers, before it exhausts the machine's memory. Never detach a script from the
session with `nohup`, a trailing `&`, `setsid`, `disown` or `start`: a long script runs in the
foreground, or as the agent's own tracked background task. Write a model fitted feature by
feature as [reference/ANALYZE.md, "Per-feature loops and memory"](reference/ANALYZE.md#per-feature-loops-and-memory)
sets out.

**When the guard stops a script** (exit code 3, or a line beginning `MEMORY GUARD: stopped`),
stop the stage:

1. Show the user that line word for word, and say in plain words that the script was stopped
   because the machine was running out of memory.
2. Read the code, and say what the script was doing, the cause, and the fix you propose.
3. Add the contents of the record file it names, `memory_guard_*.json` in the run's folder, to
   `run.json`'s `memory_guard_stops`.
4. Do not run the script again until the user approves the fix.

**When the guard refuses to run** (a line beginning `MEMORY GUARD: cannot`), tell the user. Do not
run the script any other way. Where the guard prints `MEMORY GUARD: cannot prepare the Python
environment`, give the user its report word for word and stop.

**On resuming a run, before running any script,** report each `memory_guard_*.json` in the run's
folder that `memory_guard_stops` does not yet hold, as above.

A script computes; it does not decide. Where you find yourself writing one that chooses a
threshold nobody approved, rules a pattern real, or settles what a finding claims, stop: a
threshold is the user's, put to them with a recommendation, and a finding is a member's
judgment, made in words a reader can contest.
