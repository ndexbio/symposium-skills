---
name: symposium-metabolomics
description: Analyze an untargeted LC-MS/MS metabolomics study from a GNPS2 Everything Bagel (feature-based molecular networking) task and publish the analysis into a Symposium library community, or interpret an analysis held in a library community biologically and publish the findings into any Symposium community the user chooses, the library itself included. Analyze fetches the task's feature table, spectra, annotations and molecular network, runs quality control, filtering, normalization, statistics, detection-rate and network analysis, and publishes inputs, analyses, result tables and a technical report. Interpret reads that analysis, evaluates every emerging pattern, forms and challenges biological hypotheses against the literature, and publishes findings as Arguments with a report. Query answers questions about analyses and interpretations this skill has already published in Symposium communities, from the record alone, without running either. Use for: analyze a GNPS2 task, metabolomics preliminary analysis, feature table to statistics, FBMN analysis in Symposium, interpret a metabolomics analysis, biological interpretation of metabolomics results, metabolomics hypotheses, what does this metabolomics analysis mean, what did the metabolomics analysis or interpretation in a community find, questions about published metabolomics results.
license: MIT
metadata:
  version: "0.0.0-dev"
---

# Metabolomics in a Symposium community

**The first thing you write once this skill has loaded is one line saying which mode is
starting — analyze, interpret or query — and on what. Open your first stop's message with the
same line.**
[Which mode a request starts](#which-mode-a-request-starts) says how to choose.

Two pieces of work, each ending in a Symposium community record, and a way to ask about them.

**Analyze** takes one GNPS2 Everything Bagel task and a question, and leaves in a **library
community** the task's inputs, every analysis run on them, the result tables and a technical
report. **Interpret** takes an analysis a library holds, and leaves in an **interpretation
community** the biological findings it supports, as Arguments, with a report. **Query** answers
a question about what either has published, from the record, and leaves nothing behind.

Each analyze or interpret run is a goal of its own, and everything it publishes serves that goal
alone, so any community can hold any number of runs of either mode, side by side: the library
and the interpretation community may be one community.

The science is this skill's work, and four documents set it out. This document says which mode
a request starts, how this skill's work is found in a community, what each mode gathers before
it begins, and how the work reaches Symposium. [reference/QUERY.md](reference/QUERY.md) holds
everything a query does.

## Terms

Five documents share this vocabulary. It is fixed here.

| Term | Means |
|---|---|
| **task** | one GNPS2 Everything Bagel job, named by its task ID and host |
| **feature** | one row of the task's quantification table: an m/z, a retention time and an area per sample |
| **question** | what the user wants to know from the study, in their own words |
| **mode** | analyze, interpret or query |
| **run** | one analyze or interpret's work on one question, from its inputs to its accepted report; a query is no run |
| **graph** | a goal and the artifacts that belong to it, as [Finding this skill's work in a community](#finding-this-skills-work-in-a-community) defines it |
| **library community** | a Symposium community that holds the analysis an interpretation reads; any community holding an `analyze` goal is one |
| **interpretation community** | the Symposium community an interpret run publishes into, chosen by the user: any community, the library included, or a new one |
| **stage** | one step of the analysis that ends in something published: quality control, filtering, normalization, statistics and so on |
| **pattern** | a set of features that move together with the comparison, evaluated as one thing |
| **finding** | a pattern or hypothesis the user chose to pursue, published as an Argument or a conjecture |
| **pointer** | an artifact an interpret run publishes that reproduces rows of one table of the chosen analysis, so a Ground can cite them; it links to that table by address in the same community, or by its data-server location in another |
| **draft** | a mode's results and report as they stand in the run's folder, before the user approves them |
| **reuse table** | at analyze's intake: each stage, what the library already holds for it, and whether this run reuses or redoes it |
| **overlap table** | at interpret's pattern checkpoint: each pattern and hypothesis of this run beside the finding already in the interpretation community that it matches |
| **address** | a Symposium artifact reference, written `@name` |

## Which mode a request starts

Choose the mode from what the user asked for and supplied, and say which, in one line, before
doing anything else. Start nothing silently.

| The user | Mode |
|---|---|
| gives a GNPS2 task and asks for it to be processed, analysed or checked | analyze |
| asks what an analysis means, for hypotheses, or for interpretation, naming or implying an analysis a library already holds | interpret |
| gives a task and asks a biological question in one request | analyze, and stop when it closes |
| asks a question about what an analysis or an interpretation already in a community found or holds, without asking for new work | query |
| says none of these clearly | ask, with a list: each free run to resume, a new analysis, a new interpretation, a question about published work |

**Query answers from the record and starts nothing.** It reasons over only the data it finds in
the communities and goals the user chooses, and never runs analyze or interpret, keeps no run,
and publishes nothing. Where a question needs new work, it says which mode would do it and
offers it. [reference/QUERY.md](reference/QUERY.md) sets out how a query is carried out.

**Analyze never starts interpret.** Its closing message ends by saying interpretation is
available. Interpret starts when the user asks for it, in this session or a later one. Asked in
the session that ran the analysis, it begins a new run with the library already known.

**Interpret starts from an analysis the library's record holds**, found as
[What interpret gathers](#what-interpret-gathers) sets out. An analysis still in draft is in no
record, so there is nothing to start from until its user has approved it.

**The question interpret works to** is what the user says when asking for interpretation. Where
that states no question, the analysis's question stands; confirm it with the user before
starting.

## Finding this skill's work in a community

Every look into a record for this skill's work goes this way: at analyze's intake, at
interpret's, and for every query. It is stated here once; everything else refers to it.

1. **The community.** Use the one the user names. Otherwise have Symposium list every
   data-server community the user has access to, with the access each user context has, and ask
   which one. Sync that community only, and read no other.
2. **The goals.** List the ResearchGoals in its record whose `skill` is
   `symposium-metabolomics` and whose `mode` is the one sought — `analyze` for analysis data,
   `interpret` for interpretation data — each with its `short_name`, `task`, question and the
   date it was accepted. A goal without those properties is not this skill's work; leave it out.
3. **One goal, where one is wanted.** The one the user names, by short name, task or goal name;
   otherwise, where the work needs a single goal, the user's choice from the list.
4. **A goal's graph** is the goal; every artifact whose `serves_goals` names it; and every
   artifact those cite through `inputs`, `produced_by` or the citation of a Ground, which is how
   a run cites what another run published and it reused — a stage, a table, a source. Decide it
   from those fields alone, never from an artifact's name, title or description. What a goal
   *owns* is only what names it in `serves_goals`; what it cites stays the other goal's.
5. **The data** is the chosen goal's graph; where no goal is chosen, the graphs of every goal
   listed in step 2, each fact kept with the goal it belongs to. Nothing else in the community
   is this skill's data.

An interpretation goal's graph holds its pointers. A pointer links to an artifact in the graph
of the analysis the interpretation goal names — by address in the same community, by
data-server location in another; following it stays inside that graph.

A lookup only reads: it publishes nothing and starts nothing. Say which community and goal each
thing it found comes from.

## A run publishes only for its own goal

Every analyze or interpret run opens a goal of its own, and:

- **Everything it publishes serves that goal and only that goal**: `serves_goals` names it alone.
- **It publishes nothing for another goal** — not another analysis, not another interpretation,
  whether or not related to this one, whichever community they share.
- **It supersedes only what it published itself.** Another run's artifact is never superseded,
  revised or corrected in its place; where this run disagrees with it, this run says so in its
  own artifact, citing it.
- **It may read and cite another goal's artifacts** where the lookup allows: through `inputs`,
  `produced_by` or a Ground. Reuse is always citing.

So runs of either mode share any community without touching one another's work.

## A run is new, or it is said to exist already

Before any work, once the community is chosen and its goals listed
([Finding this skill's work in a community](#finding-this-skills-work-in-a-community), steps 1
and 2), compare the run asked for with the goals of its mode there:

| Mode | A similar run exists when a goal there has |
|---|---|
| analyze | the same `task`, and a question that asks the same thing, judged by its meaning, not its wording |
| interpret | the same `analysis_goal`, and a question that asks the same thing, judged the same way |
| either | the same `short_name` |

Where one does, stop before anything else and say so: a similar run exists — its short name, its
question, the date it was accepted, and its report — and this skill does not run a mode again
over an existing goal. Offer:

1. **Ask about it** instead, as a query.
2. **A new run, under a short name of its own.** Suggest one. Say what would make it different —
   another question, other decisions — and that what the community already holds is cited, not
   published again ([What is already there is reused](#what-is-already-there-is-reused)).
3. **Stop.**

A short name is never changed without the user: where the one chosen is taken, say so and ask
for another, suggesting one.

## The run, and its working file

A run is kept as Symposium sets out for a skill built on it: its folder, its working file, which
run this agent session is working, who each command runs as, and the gate. Read that before
anything else, and follow it as written. What is this skill's own:

- **The skill's directory** is `<user home>/.symposium-metabolomics/`.
- **A run is one mode.** An analyze run publishes to the library community; an interpret run to
  the interpretation community. Each is named for that community and its short name.
- **The short name** is a few key words of the study and the question, lowercase, joined by
  underscores, made unique in the community as [reference/RECORD.md](reference/RECORD.md) sets
  out.
- **The working file holds**, beyond what every run's does: the mode; the task ID and host; the
  question, verbatim; every intake answer and every decision the user made, each with what it
  decides; the stage reached; for analyze, the reuse table as approved; for interpret, the
  address of the technical report it started from, the patterns with their state, and the
  overlap table as approved; the time the user approved the draft, in UTC, as
  `draft_approved_at`; and, once it is built, the report file's full path as `report_pdf`.
- **The run's folder holds** fetched copies of the inputs, the tables, figures and code as they
  are worked, the draft report, and the report file, until the mode closes; then it keeps only
  the working file and the report file ([reference/REPORT.md](reference/REPORT.md), Section 2.2).
- **The parts a run plays.** Analyze: the member who publishes to the library, and the context
  its gate runs as. Interpret: the member who reads the library; the member who publishes to
  the interpretation community; and the context that community's gate runs as.
- **A finished run** is one that holds its report file. Choosing it shows the report again.
- **A query keeps no run** and no working file.
- **On resuming an interpret run**, sync the library. Where the analysis it started from has
  been superseded, tell the user and ask whether to carry on from the one it started on or
  start again from the newer one.

Record each answer the user gives once, and reuse it. Ask nothing twice.

## Before you start

**Where nothing in this environment can act on a Symposium community record** — no session, no
community, no way to reach a data server — the **Symposium skill** is missing, and it is
required. Say so, and point the user at **https://github.com/ndexbio/symposium/releases** to
install it alongside this one.

**The Symposium in place has to say how a skill built on it keeps a run.** Its own routing of
what to read says whether it does. Where it does not, tell the user to update it from the same
releases page before going on.

**Python**, with numpy, pandas, scipy 1.10 or later, a plotting library and a library that
writes PDF. Check by importing them. Where one is missing, say which and how to install it, and
wait.

A query needs only the Symposium skill.

**Network access to gnps2.org**, for analyze.
[reference/GNPS2-FILES.md](reference/GNPS2-FILES.md) says how to test it and what to do where
it is refused.

## What analyze gathers

1. **The task** — its ID, and its host where the user gives one.
2. **The question.**
3. **The library community**, chosen as
   [Finding this skill's work in a community](#finding-this-skills-work-in-a-community), step 1,
   sets out: any community where this machine holds a member who can publish, whatever else it
   holds, or a new one. For a new one, standing up a data server, founding a community and
   joining it are paths Symposium documents; take the user through them. Then check that the
   run is new ([A run is new, or it is said to exist already](#a-run-is-new-or-it-is-said-to-exist-already)).
   Its `analyze` goals for this task (steps 2 and 5) are what
   [the reuse table](#what-is-already-there-is-reused) weighs.
4. **Files the task does not hold** — sample metadata, annotations the user prefers to the
   task's own, the injection order and batch of each run, the internal standards used. Ask for
   each once, where the analysis needs it and the task lacks it.

## What interpret gathers

1. **The library community**, the one that holds the user's analysis, found as
   [Finding this skill's work in a community](#finding-this-skills-work-in-a-community), step 1,
   sets out. Any access that reads the record will do.
2. **The analysis**: one `analyze` goal there, found by steps 2 and 3. Of the goals listed:
   - **One:** say that this goal is the analysis the run interprets, and go on.
   - **Several:** put them to the user as a list, and take their choice.
   - **None:** say the community holds no analysis by this skill, and ask the user to choose
     a different community or to start a new analyze.

   The chosen goal is the analysis. Record the community, the goal's address and the
   data-server location of its `technical_report` in the working file; the interpretation goal
   carries them as `library_community`, `analysis_goal` and `technical_report`
   ([reference/RECORD.md](reference/RECORD.md)). From here on, every
   analysis artifact the run uses is in the chosen goal's graph (step 5), and nothing the run
   publishes serves it ([A run publishes only for its own goal](#a-run-publishes-only-for-its-own-goal)).
3. **The interpretation community**, and a member of it who can publish, chosen as step 1 sets
   out: any community this machine can publish to — the library itself, another holding
   analyses or interpretations, an empty one — or a new one. For a new one, founding it and
   joining it are paths Symposium documents. Its earlier interpretations, the graphs of its
   `interpret` goals (steps 2 and 5), are what the overlap table and the sources already held
   are read from.
4. **The question.** Then check that the run is new
   ([A run is new, or it is said to exist already](#a-run-is-new-or-it-is-said-to-exist-already)).

Record them in the working file. The run now has what it needs.

## How this work reaches Symposium

A community defines how work becomes artifacts — completely, in its own documents. Naming its
concepts here makes this skill legible; it stands in for none of that reading.

**1. Say what you are doing, and let the community's documents answer.** You are acting as a
**Member of a community**, **publishing artifacts into its record**, each under one
**publishing role**:

| Publishing role | For |
|---|---|
| `principal` | the goal: the question the run serves, in the user's words |
| `importer` | each input brought in from GNPS2 or from the user; each literature source; each pointer |
| `analyst` | each stage of the analysis, and each table it produces |
| `researcher` | each finding argued from the tables, and the analyses a hypothesis calls for |
| `hypothesize` | a hypothesis offered before the evidence is in |
| `scout` | the hand-off note and the report |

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

**4. Sync and read the record first**, both communities for interpret, as
[Finding this skill's work in a community](#finding-this-skills-work-in-a-community) sets out. A
record is append-only, so what it already holds is cited by address and never published again.

## What is already there is reused

Read a community before writing to it. What follows says when two things are the same thing.

| Thing | The same when | Then |
|---|---|---|
| an input from GNPS2 | the same task and file, and the bytes fetched have the digest the import records | cite the import |
| an input from GNPS2 whose bytes have changed | the same task and file, another digest | a new import that names the earlier one |
| an input the user supplied | the same digest | cite the import; the file is stored once |
| a stage of the analysis | the same inputs by address, and its recorded procedure makes the decisions this run would make | cite its outputs as this run's inputs |
| a literature source | the interpretation community holds it: the same DOI; without one, the same PMID or location | cite it |
| a pointer | the community already holds a pointer to that table, from any interpretation | cite it; where more of the table is needed, this run's own pointer carrying the rest |
| an analysis a hypothesis called for | the same pointers as inputs and the same procedure | cite its outputs |

**The reuse table.** Where the library already holds work on this task, analyze shows at intake
each stage, the artifact already there, whether this run reuses it or redoes it, and why. The
stages that do not turn on the question — quality control, internal standards, feature merges,
batch correction, detection rate, the molecular network, compound classes — are reused where
their decisions still hold. The stages that do — group-aware filtering, the statistics for this
comparison, covariates, sensitivity — are run for this question, taking the reused outputs as
inputs. The user approves or changes the table before any work starts. A run asking the same
thing as one already there has been stopped before this
([A run is new, or it is said to exist already](#a-run-is-new-or-it-is-said-to-exist-already)).

**The overlap table.** A finding is a judgment, with no identifier to match on, so a second
interpretation would say the first again in other words. Before interpret publishes anything,
at the pattern checkpoint, show each pattern and hypothesis of this run beside the finding
already in the graph of an `interpret` goal there that names the same analysis, that it matches — the same features or families, the
same direction — marked one of:

| Mark | Means | This run publishes |
|---|---|---|
| already there, agrees | the same finding on the same evidence | nothing; its report links the earlier finding |
| already there, more to say | new evidence, another scope, or another judgment | one artifact of this run's own that builds on or contests the earlier finding, citing it, as the community's documents set out; never a supersession of it |
| new | no earlier finding covers it | the finding |

The user approves or changes the table. Only what it marks is published.

**What this cannot catch.** A paper with no identifier, a preprint and its published version, or
two members publishing at one moment can each leave two artifacts for one thing. Where you find
such a pair, cite the earlier, and name the pair in the report so a reader does not take one
source for two.

## Carry out the mode

**Analyze**

1. → **[reference/GNPS2-FILES.md](reference/GNPS2-FILES.md)** — find and fetch the task's
   files.
2. → **[reference/ANALYZE.md](reference/ANALYZE.md)** — the analysis, stage by stage, each
   decision put to the user with a recommendation.
3. → **[reference/REPORT.md](reference/REPORT.md)** — the technical report.

**Interpret**

1. → **[reference/INTERPRET.md](reference/INTERPRET.md)** — read the analysis, evaluate every
   emerging pattern, stop for the user to choose, then pursue, challenge and refine.
2. → **[reference/REPORT.md](reference/REPORT.md)** — the main and the full report.

**Query**

1. → **[reference/QUERY.md](reference/QUERY.md)** — find the data the question refers to,
   answer from it, and start nothing.

Batch and drift correction is the one computation this skill ships as code:
[scripts/qcrsc.py](scripts/qcrsc.py). [reference/ANALYZE.md](reference/ANALYZE.md) says when it
runs.

## A mode works in its folder, and publishes on approval

A record keeps everything it accepts, and a user who sees a result usually wants it changed. So
a mode keeps its work out of the record until the user has approved it.

1. **Work in the run's folder.** Inputs fetched, tables, figures, code, the draft report.
   Record each decision in the working file as it is made.
2. **Show the draft report** in the conversation, as Markdown, and stop. The user revises as
   often as they like. Every revision is made in the run's folder and shown again.
3. **Confirm what leaves this machine**, before storing or publishing anything: the question as
   it will be published, word for word, since it may hold paths and names. The question is the
   user's request word for word; never offer a reworded version of it; and each file the
   user supplied that will be stored with the community, since it may describe study subjects.
   Where the question holds a credential, stop and ask.
4. **On approval, publish**, in the order the addresses require: the goal; the inputs; each
   Analysis, then its outputs; then what stands on them; the report last. Validate each before
   submitting it. Send the first of a kind alone, and release the rest of that kind once it is
   accepted.
5. **A change asked for after approval** is a new artifact that supersedes the one it corrects,
   with what changed and why, and the mode closes again.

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
  embeds none.
- **A figure** is held beside the table it plots, with a line saying how to read it that states
  no result.
- **A schematic plots no values**, so it has no table to sit beside. An interpretation
  schematic is held as an image beside the finding it illustrates, and the overview schematic
  beside the report, each with a line saying how to read it. It shows a reading of the
  evidence; nobody argues from it.
- **Code that ran** is held as a file and cited from the Analysis whose procedure it carried
  out.
- **A file stored with a community carries the run's short name in its own name.**
- **A request to someone who is not at this terminal** — a file only they have — is a Message
  to them, in the community the run publishes to.

## Interpret publishes into its own community, for its own goal

Everything interpret finds or makes — literature, data it fetches, the analyses a hypothesis
calls for, findings, conjectures, the report — is published in the interpretation community and
serves the interpretation goal alone
([A run publishes only for its own goal](#a-run-publishes-only-for-its-own-goal)). The analysis
is only read. Where the interpretation community is not the library, nothing at all is published
in the library. Where the run shows that something the analysis published is wrong, the
correction is the run's own finding, and its report names the analysis artifact it corrects.

## Interpret cites the analysis

A Ground cites an address in its own record.

**The analysis in the same community.** A Ground cites the analysis's tables directly, where the
analysis embeds them. For a table the analysis holds as a file, publish a pointer of this run's
own carrying the rows the finding turns on, with the table's artifact in `inputs`.

**The analysis in another community.** The library is another record. For each table of the
chosen analysis a finding or an analysis uses, publish a pointer in the interpretation community,
as the same type the library gave it:

- **the content, reproduced exactly** — the rows or the text. Where the library embeds the
  content, reproduce what it embeds. Where the library holds a table as a file, fetch the file
  and carry the rows the finding turns on, each exactly as the file has it;
- a link back: the location at which the library community's data server serves that artifact,
  marked as one a Ground may not cite, with how a reader who has access to the library fetches
  it;
- an `import_method` saying the content is reproduced from an artifact in the library
  community, which one, which rows, and that names written as literals belong to
  that community.

**Copy by script, and compare** the pointer's content with its source, byte for byte, before
submitting. Grounds cite the reproduced content, by the exact cells or the exact words.

## Literature goes into the interpretation community

Interpret searches the literature as [reference/INTERPRET.md](reference/INTERPRET.md) sets out,
in the course of the work. Every source it finds is published in the interpretation community,
and a finding cites it there directly.

1. List by DOI the sources in the graphs of the interpretation community's `interpret` goals.
2. **A source it holds:** cite it. Where a finding needs more of it than the community holds,
   publish an artifact that carries the rest and cites the source.
3. **A source it does not hold:** publish it, and wait for the community's gate to accept it
   before any finding cites it. Sync immediately before publishing it.

How a source is brought in — what it becomes, what of it is embedded, what may be grounded on —
is the community's documents' to say, and they are read in
[How this work reaches Symposium](#how-this-work-reaches-symposium). This skill adds nothing to
them.

## When a mode is done

→ **[reference/REPORT.md](reference/REPORT.md)**

The report is published last, as an artifact. Once the gate has accepted it, build the report
file from the accepted artifact, as a PDF, in the run's folder. Close the mode by showing the
report in full in the conversation, with the report file's full path as the last line. The same
document fixes the report's skeleton, the file's name and the closing message.

Analyze's closing message says, before that last line, that interpretation is available.

### If the gate refuses

Report what the gate said, and stop there. What to change is the user's decision.

## Where this stops and asks

**Analyze**

1. **The reuse table**, where the library already holds work on this task.
2. **Each decision the analysis turns on**, gathered into as few stops as the analysis allows,
   each with a recommendation, the alternatives and what each would change.
3. **The removed-feature review and the technical follow-ups**
   ([reference/ANALYZE.md](reference/ANALYZE.md), Sections 15 and 17.2): the features flagged
   as possibly removed in error, and the follow-ups recommended, each put to the user before
   the draft is written.
4. **The draft technical report.**
5. **What leaves this machine**, before publishing.

**Interpret**

1. **Intake**: the defaults, accepted or changed.
2. **The pattern checkpoint**: every pattern evaluated, the overlap table, and the choice of
   what to pursue.
3. **Each group of further analyses**, before it runs.
4. **The draft reports.**
5. **What leaves this machine**, before publishing.

Every stop ends by saying what is needed from the user: the recommendations, and the questions.

## On scripts

The analysis is code written for the study in hand — loading the tables, filtering, fitting
models, drawing figures, building the report. Write it, keep it in the run's folder, and
publish what ran with the Analysis it carried out. [scripts/qcrsc.py](scripts/qcrsc.py) is the
one piece shipped, because a correction validated against a reference implementation should not
be rewritten each time.

A script computes; it does not decide. Where you find yourself writing one that chooses a
threshold nobody approved, rules a pattern real, or settles what a finding claims, stop: a
threshold is the user's, put to them with a recommendation, and a finding is a member's
judgment, made in words a reader can contest.
