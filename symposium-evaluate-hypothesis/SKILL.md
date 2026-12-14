---
name: symposium-evaluate-hypothesis
description: Evaluate a scientific hypothesis against a curated corpus held in a Symposium community, and publish the evaluation into a second Symposium community record. Takes one hypothesis stated "If [Cause], then [Effect], because [Rationale]", the research goals whose work is the corpus, and a community to evaluate in. A team of members decomposes the hypothesis into testable claims, names rival explanations, fixes the judging criteria, collects and appraises evidence from the corpus, judges each claim, challenges the judgments, integrates a verdict, proposes what would settle the open points, and writes a fixed-format assessment report. Use for: evaluate a hypothesis, test a hypothesis against the literature, assess the evidence for a hypothesis, hypothesis verdict, does the corpus support this hypothesis, hypothesis evaluation report, evaluate a hypothesis in Symposium.
license: MIT
metadata:
  author: "UC San Diego Trey Ideker Lab"
  version: "0.0.0-dev"
---

# Evaluating a hypothesis

One hypothesis and a corpus in. An evaluation in a Symposium community record out: the claims the
hypothesis stands on, an Argument judging each against the corpus, the challenges to those
judgments, a verdict, and a report.

The science is this skill's work, and
**[reference/HYP-EVAL.md](reference/HYP-EVAL.md)** is where it is set out. This document gathers
what that process needs before it can start — three inputs, a team, and a record to publish to —
and says how the work reaches Symposium.

## Terms

Four documents share this vocabulary. It is fixed here.

| Term | Means |
|---|---|
| **hypothesis** | one statement of the form `If [Cause], then [Effect], because [Rationale]` |
| **clause** | one of its three parts: cause, effect, rationale |
| **corpus goal** | a research goal, in a community this machine reads, whose graph is evidence for this run |
| **corpus skill** | the skill whose runs opened the corpus goals, or none where the user lists every research goal |
| **corpus** | the union of the corpus goals' graphs, each artifact kept with the goal it came from |
| **corpus copy** | a reader's own copy of a corpus community's record, on this machine |
| **eval community** | the Symposium community this run publishes the evaluation into |
| **goal** | the run's `ResearchGoal` in the eval community: the hypothesis, which every artifact the run publishes serves |
| **claim** | one testable statement the hypothesis stands on, with what would count against it |
| **rival** | another explanation of the same observations |
| **criteria** | the verdict scale, the certainty scale and the integration rule, fixed before evidence is read |
| **item** | one place where one corpus source bears on one claim |
| **pointer** | an artifact in the eval community that reproduces what the corpus holds of one source and links back to it, so a Ground can cite it |
| **role** | one of the team's six scientific jobs: Lead, Methodologist, Librarian, Analyst, Skeptic, Adjudicator |
| **publishing role** | the Symposium role a member publishes under |
| **roster** | which member holds which role |
| **review display** | a table, a line of synopsis and the choices, drawn at each stop |
| **address** | a Symposium artifact reference, written `@name` |

## The run, and its working file

Every run is kept as Symposium's `RUNS.md` sets out, with its `run` commands, and publishes
through Symposium's `publishing` commands. What is this skill's own:

- **What its runs are about** is the hypothesis. Each run's short name is a few of its key words,
  lowercase, joined by underscores.
- **Starting a run.** When a new evaluation is about to start, draw the short name from the
  hypothesis and run `/symposium run start --skill symposium-evaluate-hypothesis --short-name
  <short_name> --retain-unfinished 14 --retain-finished 21`. The short name is lowercase letters
  and digits joined by underscores; where `run start` refuses one, correct it and run it again. At
  every later sitting of the run, run the same command with the same short name before anything
  else. Runs are kept 14 days unfinished and 21 finished, because the report file lives in the
  run's folder.
- **`run.json` holds**, beyond the fields `RUNS.md` sets out: the hypothesis, word for word;
  `corpus_skill`; the corpus goals captured, as `corpus_sources`; `prior_evaluation`, where the run
  builds on one; `roster`, a list of `{role, handle, publishing_role}`, one per role, and `admin`,
  the admin's handle;
  the address of everything the gate has accepted; and, once it is written, the report file's full
  path as `report_file`. Its `status` is one of `intake`, `roster`, `claims`, `evidence`,
  `judging`, `challenge`, `verdict`, `report`, `closed`. Set `status` as the run reaches each stage: `intake` at once after `run start`, and each later label as its stage begins. `run.json` is written as each answer is given, never saved up for later.
- **`publishing.json`** is written by Symposium's `publishing` commands; read it with
  `/symposium publishing status --skill symposium-evaluate-hypothesis`.
- **The run's folder holds** its goal-chooser files, the corpus index, the drafts, what each
  sub-agent returns, and the report file. Every file the run writes goes there — an artifact's
  JSON, a script's output, a sub-agent's blind verdict — and nowhere else.
- **A finished run** is one whose report file has been written; `/symposium run finish` marks it.

Write each decision and each accepted artifact to `run.json` as it happens. A run that stops for
any reason resumes by running `run start` with its short name, reading `run.json`, then syncing and
taking what has been accepted from the record itself. A run whose report the gate has accepted,
and whose report file is not there, takes up at writing it.

**You are the one writer of `run.json`.** A sub-agent returns what it did as a file of its own in
the run's folder, named for the artifact, and you record it.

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
isolation levels and sizing what a run publishes.** `/symposium --help` lists its commands, and its own routing of
what to read says what it documents. Where either is missing, tell the user to update it from the
same releases page before going on.

**Then run `/symposium run start …`** ([The run, and its working file](#the-run-and-its-working-file))
before you read or write anything.

## The goal chooser finds every community and goal

**The goal chooser is the only way the run finds a community or a goal:** before a community is
captured, read nothing in it, and list no community's goals yourself. Each call site runs in the
run's folder, after `run start` has succeeded. Each runs `goal-chooser capture` also where the
user's prompt already names all it asks; only the dialog that follows capture writes a response.
For each call site, write its request below, with `user_provided` holding what the user's prompt
names, to `goal_chooser.<call site>.request.json` in the run's folder; run `/symposium goal-chooser
capture --skill symposium-evaluate-hypothesis --call-site <call site>`; and read what was captured,
wherever it is needed, with `/symposium goal-chooser response --skill symposium-evaluate-hypothesis
--call-site <call site>`.

**The order at intake:** the hypothesis; the corpus skill, then `hyp_eval.corpus`;
`hyp_eval.output`, then the similar-evaluation stop; then `hyp_eval.prior`; then `publishing start`.

## Input 1 — The hypothesis

A hypothesis states all three clauses: `If [Cause], then [Effect], because [Rationale]`.

Where one is missing, say which, and work with the user to state it. The rationale is the one
people leave out, and it is the clause the mechanism claims are drawn from: an evaluation of a
hypothesis with no rationale can say whether the effect follows the cause and nothing about why.

## Input 2 — The corpus

The research goals the evaluation is judged against, of any skill.

**1. The corpus skill.** Where the prompt names the skill that made the goals, use that name.
Otherwise ask, and wait for the answer: "Which skill made the research goals to evaluate against? The default is
`symposium-curate-data`; clear it to choose from every research goal, of any skill." Record the
answer in `run.json` as `corpus_skill` the moment it is given, before the call site runs: a skill name, or empty.

**2. The request**, at the call site `hyp_eval.corpus`. `skill` is the corpus skill; where the user
cleared it, leave `skill` out, and the chooser lists every research goal:

```json
{"call_site": "hyp_eval.corpus", "purpose": "the research goals the evaluation is judged against",
 "skill": "<corpus skill>", "goal_filter": {}, "access": "read", "communities": "one_or_more",
 "new_community": false, "goals_per_community": "one_or_more",
 "when_no_matching_goals": "another community, or another corpus skill"}
```

**3. Capture.** Where the user asks for another corpus skill during the dialog, ask the question
again and run the call site again; that overwrites its two files.

**4. The record.** The goals captured go on the evaluation's goal as `corpus_sources`, a list of
`{community, goal, skill}`, `skill` being each goal's own `skill` property, or empty where it
carries none.

**5. What it reads.** `hyp_eval.corpus` runs at **Sealed Read**, a Symposium goal isolation
level. The corpus is the set `/symposium goal-chooser graph --skill symposium-evaluate-hypothesis
--call-site hyp_eval.corpus` gives, each artifact tagged with its community, as
[HYP-EVAL.md](reference/HYP-EVAL.md#read-the-corpus-once) reads it. Evidence is what those
artifacts embed — passages, tables, extracted Arguments. Retraction and correction qualify an item,
as the corpus artifact states them; they are not evidence ([HYP-EVAL.md](reference/HYP-EVAL.md#phase-6--appraise)).

**No earlier evaluation is read before the claim set is preregistered:** one seen before would
steer it. How each artifact is built comes from `RECORD.md` and Symposium's documents, never from
another run's artifacts.

**Several corpus goals:** a claim drawing on more than one corpus says which, and the report lists
every corpus goal it drew on.

## Input 3 — The eval community

Where the evaluation is carried out and published, at the call site `hyp_eval.output`:

```json
{"call_site": "hyp_eval.output", "purpose": "the community the evaluation is published to",
 "skill": "symposium-evaluate-hypothesis", "access": "publish", "communities": "exactly_one",
 "new_community": true, "goals_per_community": "none"}
```

`hyp_eval.output` runs at **Sealed Read** and **Captured Publish**: the run's artifacts cite its
own goal's artifacts, and the goals `hyp_eval.corpus` and `hyp_eval.prior` captured, a corpus
source through a pointer ([RECORD.md](reference/RECORD.md#pointers)), as a link-back copy, even
where the corpus is in the eval community.

**Capture first.** Run the call site before anything is founded. A community to be created is the
one the user names in the dialog. Once the response is written, found it with its admin alone; the team's members are invited only after the roster is approved.

**A community to be created** is founded with its admin, who runs the gate and publishes nothing,
and joined on this machine. Take the user through Symposium's path for it — standing up a data
server where there is none, founding the community, and joining its admin — rather than working
around it. Keys and invites move as files; a key, a passphrase or an invite belongs in a file, and
the chat is somewhere it may not go.

**The admin handle** the run needs there, to invite its team and to run the gate, is read from
`/symposium use`: the sessions this machine holds in that community with the `community-admin`
role. Use the one there is; where there are several, the user chooses from the list. Record it in
`run.json`.
For a community to be created, the admin handle is the user's choice, asked together with the
community's name, before anything is founded.

### A similar evaluation stops the run

Once the eval community is captured, list its goals with `/symposium goals --where
skill=symposium-evaluate-hypothesis --where mode=hyp_eval --user-context <admin context>`: their
names and properties, and nothing of their work. Where one evaluates the same hypothesis — the same
statement, or one judged to ask the same thing — or carries the same short name, say so, show its
name, hypothesis, short name and date, and offer three choices as a list:

- **Build on it** — it is captured at `hyp_eval.prior`, and recorded as `prior_evaluation`.
- **A new run, under a short name of its own** — suggest one; the earlier artifacts stay as they
  are and this run cites none of them.
- **Stop.**

Nothing is read, drafted or published before the user chooses.

The check runs where the eval community already exists; a community the run founds holds no evaluation, and the check does not apply.

### An earlier evaluation to build on

The call site `hyp_eval.prior` runs in every run, whether or not the similar-evaluation stop found
one. It runs after the similar-evaluation check, as the intake order sets out. Its `user_provided` holds the evaluation chosen at that stop, where one was, so its capture
confirms the choice; otherwise the user may name an earlier evaluation in another community. Where
the user names none, the response captures no community:

```json
{"call_site": "hyp_eval.prior", "purpose": "an earlier evaluation to build on",
 "skill": "symposium-evaluate-hypothesis", "goal_filter": {"mode": "hyp_eval"}, "access": "read",
 "communities": "zero_or_one", "new_community": false, "goals_per_community": "zero_or_one"}
```

`hyp_eval.prior` runs at **Sealed Read**. A goal captured here is recorded as `prior_evaluation`
(`{community, goal}`). It is read only once the claim set is accepted, with `/symposium
goal-chooser graph --skill symposium-evaluate-hypothesis --call-site hyp_eval.prior`, by
iterating over it, as Symposium sets out for reading an input set. The new
evaluation cites its artifacts — directly in the same community, by pointer from another — and
publishes only for its own goal.

### Start publishing, before any work

As "The flow at a call site" of Symposium's `publishing` commands sets out: the gate runs on this
host as the admin, so write `{"hypothesize": ["ClaimSet"]}` to `role_types.json` in the run's
folder and run `/symposium publishing start --skill symposium-evaluate-hypothesis --community
<eval community> --goal-name-property short_name --gate-handle <admin> --role-types
<run folder>/role_types.json`, adding `--size-classes <skill>/reference/size_classes.json`,
`<skill>` being the folder this SKILL.md is in. Where the user says the gate runs elsewhere, pass `--no-gate` in
place of `--gate-handle`. Where it refuses because the short name is taken, ask the user for
another and run it again with `--goal-short-name <n>`. This checks the short name and the gate,
registers the skill's own type, and has every artifact sized when published
([reference/size_classes.json](reference/size_classes.json), under Symposium's
`reference/SIZING.md`); nothing is published until the roster is approved and the
team has joined.

## What the run publishes, and under which names

**[reference/RECORD.md](reference/RECORD.md) fixes every artifact the run publishes**: its type,
its member and publishing role, its name, and the properties, tables, columns and values always in
it. Where it and another document of this skill disagree on a name, it is right.

**The goal anchors the evaluation.** Each run opens one `ResearchGoal`, published by the Lead
under `principal`, topic `goal`, its `text` the hypothesis word for word and nothing else, its
`description` the framing `HYP-EVAL.md`, phase 1, sets out, carrying these properties:

| Property | Value |
|---|---|
| `skill` | `symposium-evaluate-hypothesis` |
| `mode` | `hyp_eval` |
| `short_name` | the goal short name: `goal_short_name_default` in `/symposium publishing status` |
| `corpus_sources` | the corpus goals, each `{community, goal, skill}` |
| `prior_evaluation` | `{community, goal}`, where the run builds on one |

**Every other artifact names that goal alone in `serves_goals`.**

**Every artifact is named `<account>_<role>_<short name>_<topic>_v<N>`**, as Symposium names
artifacts, with the goal short name as `<short name>` and the topics `RECORD.md` fixes; `_v2` is a
correction that supersedes `_v1`.

## How this work reaches Symposium

The eval community defines how reasoning becomes artifacts — completely, in its own documents.
Naming its concepts here makes this skill legible; it stands in for none of that reading.

**1. Say what you are doing, and let the community's documents answer.** You are acting as each of
several **Members of the eval community**, **publishing artifacts into its record**,
each under one **publishing role**: `principal` to set the goal, `hypothesize` to state claims and
propose tests, `importer` to bring corpus sources within reach, `researcher` to appraise, to argue
from evidence and to give the verdict, `critic` to contest, `scout` to write the report.

**2. Read, before building anything:** the **operating instructions for a Member**; the
**charter of each of those six publishing roles**; the **standing policies** on what may be
embedded from a source, on what a rendering may change, and on how Members contest one another;
the community's account of **the canonical form of an artifact**; and how a skill's own artifact
types are registered for a run. Follow every onward reference they make.

**3. Check you arrived.** Before you build, say in your own words:

| What you must be able to say | Which means you reached |
|---|---|
| what an Artifact, an Assertion, a Ground and an Assumption are; what an Argument's verdict, rationale and scope hold; how one artifact addresses another | the specification |
| what a goal is, why nothing may ground on it, and why the account that sets it stays apart from the gate | the principal's charter |
| what a conjecture may be published as, and what it must state to be testable | the hypothesizer's charter |
| what `import_method` has to state, and how content held outside the record is described and cited | the importer's charter and the canonical form |
| what a researcher may and may not ground on, and what an Analysis and its output hold | the researcher's charter |
| what contesting an Argument amounts to, and what it leaves standing | the critic's charter and the discourse policy |
| what a survey may say, and why it grounds nothing | the scout's charter |
| what may be embedded from a source, and what a rendering may change | the embedding and fidelity policies |
| what registering a type for a role changes, and what decides whether it is groundable | Symposium's account of a skill's own types |

Where you cannot say one of them, you have read too little: go back and find what covers it. None
of it is restated here, and where this skill and the community's own documents disagree, **the
community's documents are right.**

**4. Sync; on resuming, read only this goal's own artifacts.** The eval record is append-only;
what this run already published is carried on, not published again. Other evaluations in it are
not read; this run's artifacts carry their own short name and stay apart from them.

## Who acts, and the gate

**Each submission names its member.** You and your sub-agents publish each artifact with
`/symposium publishing publish --skill symposium-evaluate-hypothesis --publisher-handle <member>
--role <publishing role> <artifact.json>`, as the member whose role authors it, as the roster in
`run.json` records them. Validate each before submitting it. Nothing is published with Symposium's
own `publish`, and nothing as the admin. Reading a corpus community names the `user_context` its
call site captured.

**The goal opens after the roster.** Once the roster is approved and the six members have joined,
activate the step `open_goal`: the gate is started as the admin where it runs on this host, and the
Lead submits the goal under `principal`. Every later artifact goes out at `ready`. Once the report
is accepted, run `/symposium publishing finish --skill symposium-evaluate-hypothesis
--publisher-handle <Adjudicator>`.

**You decide the order.** An artifact cites only what the gate has accepted, so you release a
layer of work to sub-agents once what it cites is in the record.

[reference/HYP-EVAL.md](reference/HYP-EVAL.md) sets out who does what in parallel, what goes in a
sub-agent's brief, and how a decision is read.

## Carry out the evaluation

→ **[reference/HYP-EVAL.md](reference/HYP-EVAL.md)**

Settle the roster and stand up the team. Read the corpus once and index it. Then eleven phases:
frame, decompose, claims and criteria, coverage, collect, appraise, judge, challenge, integrate,
what would settle it, report. Each ends in something published, in layers, each layer released
once the gate has accepted what it cites.

### When it is done: the evaluation report

→ **[reference/EVAL-REPORT.md](reference/EVAL-REPORT.md)**

One report, a header and eight sections, the same shape for every hypothesis. Fill the skeleton it
carries rather than composing one.

Publish it. Once the gate has accepted it, write **the report file** from the accepted artifact:
the report and everything else the record holds about it, as Markdown, in the run's folder. Then
run `publishing finish` and `/symposium run finish`. Close the run by showing that file's content
to the user in full, with the file's full path as the last line. The same document fixes the
file's name, what it holds and the closing message.

### If the gate refuses

Report what the gate said, and stop there. What to change is the user's decision.

## Where this stops and asks

**The inputs ask first.** The corpus skill question, where the prompt names no skill, waits for the user's answer: the default is offered, never assumed. Each goal-chooser dialog waits for the user wherever `capture` leaves a choice, and writes the response from the user's answer. Where `capture` leaves none (the prompt names all it asks, and what matches is exactly what the request allows), the dialog says what is used and writes the response at once, after its own `capture`. No response is written without its call site's `capture` run first, in this run's folder. Every call site ends with its response written, and nothing in its communities is read before; what was captured is read only with `goal-chooser response`. A community to be created is the one the user names; the run never names one.

Then four places, each drawn as a review display:

1. **A similar evaluation**, once the eval community is captured and only where it holds one —
   build on it, a new run under its own short name, or stop.
2. **The roster**, before any member is invited — approve, change, or cancel.
3. **The claim set and criteria**, before they are published and before evidence is read —
   approve, revise, regenerate, or cancel.
4. **Corpus coverage**, only where no source in the corpus runs the test that a claim the
   hypothesis stands on needs — continue, revise the claims, or cancel.

Past the inputs, everything else runs through.

## On scripts

This skill is prose. Code written in the moment — indexing the corpus copy, tallying items by
claim, copying a source's content into its pointer and comparing the two, testing that every
quotation appears in the pointer it cites — is ordinary work; write it, use it, discard it.

A script that *decides* something is a different matter. Where you find yourself writing one that
rates an item, rules on a claim or picks a verdict, stop: that judgment is a member's, made in
words a reader can contest, and compiling it into code leaves the record holding a number where
the reasoning should be.
