---
name: symposium-curate-data
description: Build a grounded literature corpus for a scientific hypothesis and publish it into a Symposium community record. Takes one hypothesis stated "If [Cause], then [Effect], because [Rationale]", searches the literature and data repositories for the sources that bear on it, expands one citation hop, resolves access, puts the corpus to the user for review, then hands it to Symposium to publish as ScientificPublication, Data and Argument artifacts. Use for: curate sources for a hypothesis, build a literature corpus, find papers supporting or contradicting a hypothesis, import scientific publications into a community record, gather evidence for a Symposium record.
license: MIT
metadata:
  author: "UC San Diego Trey Ideker Lab"
  version: "0.0.0-dev"
---

# Curating data for a hypothesis

One hypothesis in. A grounded corpus in a Symposium community record out: one
`ScientificPublication` per source, the passages and tables that ground on it, and an Argument
extracted from each.

Finding those sources is this skill's work, and it is most of this document. Turning them into
artifacts is Symposium's work, and step 7 hands it over.

## Terms

Five documents share this vocabulary. It is fixed here.

| Term | Means |
|---|---|
| **hypothesis** | one statement of the form `If [Cause], then [Effect], because [Rationale]` |
| **clause** | one of its three parts: cause, effect, rationale |
| **facet** | a concept drawn out of a clause — an entity, method, population or outcome — and the vocabulary a run searches with |
| **index** | a service queried for works: OpenAlex, Europe PMC, Crossref, PubMed, bioRxiv, Semantic Scholar |
| **repository** | a service holding deposited data: MassIVE, GNPS, MetaboLights, Metabolomics Workbench, PRIDE |
| **hit** | one result an index returned, before identity is resolved |
| **work** | what identity resolves a set of hits to — a preprint and its published version are one work |
| **origin** | a work the search kept as a direct answer to the hypothesis, and a starting point for traversal |
| **source** | a work that is in the corpus |
| **corpus** | the sources this run will publish |
| **row** | a source as the review table shows it, as [`CURATING.md`](reference/CURATING.md#the-review-display) sets it out |
| **location** | a URL, DOI or accession where a document lives |
| **address** | a Symposium artifact reference, written `@name` |
| **the record** | the Symposium community record being published to |
| **goal** | the run's `ResearchGoal`: the hypothesis, which every artifact the run publishes serves |
| **corpus index** | the run's last artifact, naming every source of the corpus by address |

## The run, and its working file

Every run is kept as Symposium's `RUNS.md` sets out, with its `run` commands, and publishes
through Symposium's `publishing` commands. What is this skill's own:

- **What its runs are about** is the hypothesis. Each run's short name is a few of its key words,
  lowercase, joined by underscores.
- **Starting a run.** When a new curation is about to start, draw the short name from the
  hypothesis and run `/symposium run start --skill symposium-curate-data --short-name
  <short_name>`. The short name is lowercase letters and digits joined by underscores; where `run
  start` refuses one, correct it and run it again. At every later sitting of the run, run the same
  command with the same short name before anything else. Runs are kept for Symposium's default
  retention.
- **`run.json` holds**, beyond the fields `RUNS.md` sets out: the hypothesis, word for word; the
  facets; the scale; every source with everything known about it; the decisions and publications
  recorded against each; the handle of the member who publishes; and `reuse`, the answer to
  "Reuse existing data?": exactly the string `"none"` or `"goals"`. The communities and goals
  `curate_data.reuse` captured stay in its response file,
  `goal_chooser.curate_data.reuse.response.json`, and nowhere else. Its `status` is one of
  `intake`, `search`, `review`, `publishing`, `closed`.
- **`publishing.json`** is written by Symposium's `publishing` commands; read it with
  `/symposium publishing status --skill symposium-curate-data`.
- **The run's folder holds** its goal-chooser files, fetched copies, drafts, and what each
  sub-agent returns. Every file the run writes goes there — a `community.json`, an artifact's
  JSON, a script's output — and nowhere else.
- **A finished run** is one whose closing report has been given. Once it is given, set `status`
  to `closed` in `run.json`, then run `/symposium run finish`, which marks it finished.

The review table, as [`CURATING.md`](reference/CURATING.md#the-review-display) sets it out, is
redrawn after every action, so render it from `run.json` rather than from memory, and write each
action to it before redrawing. A run that stops for any reason — the review loop, the hand-off, a
lost session — resumes by reading it.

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

**An OpenAlex API key, where the user has one.** OpenAlex answers requests without a key from one
small free daily budget, shared by everything on the user's network; once it is spent, OpenAlex
answers nothing more that day. A user's own free key has a budget of its own. Check whether the key
file `~/.config/openalex/api_key` exists and is not empty (`test -s`), without reading it out. Where
it is absent, tell the user once, and go on: the run works without it, but where the shared budget
runs out, the search and the hop go on at the other indexes and the open-copy lookup cannot run. A
free key comes from **https://openalex.org/settings/api**; saved alone in
`~/.config/openalex/api_key`, every later run uses it. How the key is used is
[searching](reference/SEARCHING.md#an-openalex-api-key)'s.

**Then run `/symposium run start …`** ([The run, and its working file](#the-run-and-its-working-file))
before you search or write anything.

## Where the corpus is published

Everything this run produces goes into a **Symposium community record** — append-only, and
decided by a gate. So settle where, before searching anything, at the goal-chooser call site
`curate_data.output`; then whether to reuse data already published, at `curate_data.reuse`.

**The goal chooser is the only way the run finds its community and what it reuses.** Each call
site runs in the run's folder, so `run start` has succeeded first. It runs `goal-chooser capture` also where the user's prompt already names the
community; only the dialog that follows capture writes a response. Write the request below, with
`user_provided` holding what the user's prompt names, to
`goal_chooser.curate_data.output.request.json` in the run's folder; run `/symposium goal-chooser
capture --skill symposium-curate-data --call-site curate_data.output`; and read what was captured,
wherever it is needed, with `/symposium goal-chooser response --skill symposium-curate-data
--call-site curate_data.output`.

`curate_data.output` — the community the corpus is published to:

```json
{"call_site": "curate_data.output", "purpose": "the community the corpus is published to",
 "skill": "symposium-curate-data", "access": "publish", "communities": "exactly_one",
 "new_community": true, "goals_per_community": "none"}
```

**A community to be created** is founded with two handles: its admin, who runs the gate and
publishes nothing, and one member, who publishes every artifact. Take the user through
Symposium's path for it — standing up a data server where there is none, founding the community
with both handles, and joining both on this machine — rather than working around it. Keys and
invites move as files; a key, a passphrase or an invite belongs in a file, and the chat is
somewhere it may not go.

**In an existing community**, the member who publishes is the session the call site captured.

**Then ask: "Reuse existing data?"**, every run, right after `curate_data.output` is captured
and before anything is read. Record the answer in `run.json` as `reuse`. The answer sets the
goal isolation levels the run works at, Symposium's levels, named here and nowhere restated:

- **No:** `curate_data.output` runs at **Open Read** and **Bounded Publish**. The run reads only
  its own goal's artifacts, and publishes every source it uses for its own goal; duplicates are
  removed within the run only.
- **Yes:** capture what may be reused at `curate_data.reuse`, as at the first call site: write
  the request below to `goal_chooser.curate_data.reuse.request.json`, run `goal-chooser capture`,
  hold the dialog, and write the response. The user chooses at least one goal; a community alone
  is not a choice. Any community this machine reads may be chosen, the output community
  included. `curate_data.reuse` runs at **Open Read**, and `curate_data.output` at **Open Read**
  and **Captured Publish**.

`curate_data.reuse` — the curations whose sources this run may reuse:

```json
{"call_site": "curate_data.reuse", "purpose": "the curations whose sources this run may reuse",
 "skill": "symposium-curate-data", "goal_filter": {"mode": "curate_data"}, "access": "read",
 "communities": "one_or_more", "new_community": false, "goals_per_community": "one_or_more"}
```

**What may be reused** is the set `/symposium goal-chooser graph --skill symposium-curate-data
--call-site curate_data.reuse` gives. Before a source is searched for, look for it there by DOI,
then PMID, then title; where it is held, reuse it instead of publishing it again. **Only the
publication is reused:** a reused `ScientificPublication` still gets this run's own passages,
tables and Argument, published for this run's goal and citing it, so the goal's graph holds the
evidence for every source. A publication held in the output community is cited directly; one held
in another community enters through a link-back copy in the output community, as Captured Publish
sets out.

**Then start publishing, before searching**, as "The flow at a call site" of Symposium's
`publishing` commands sets out: settle the gate with the user, then run `/symposium publishing
start --skill symposium-curate-data --community <community> --goal-name-property short_name
(--gate-handle <h> | --no-gate)`, adding `--size-classes <skill>/reference/size_classes.json`,
`<skill>` being the folder this SKILL.md is in. Where it refuses because the short name is taken,
ask the user for another and run it again with `--goal-short-name <n>`. This checks the short name
and the gate, and has every artifact sized when published
([reference/size_classes.json](reference/size_classes.json), under Symposium's
`reference/SIZING.md`); nothing is published until the review table, as
[`CURATING.md`](reference/CURATING.md#the-review-display) sets it out, is approved.

## What the run publishes, and under which names

**[reference/RECORD.md](reference/RECORD.md) fixes every artifact the run publishes**: its type,
its role, its name, and the properties, tables, columns and values always in it. Where it and
another document of this skill disagree on a name, it is right.

**How each artifact is built** comes from `RECORD.md` and Symposium's documents, never from
another run's artifacts.

**The goal anchors the corpus.** Each run opens one `ResearchGoal`, publishing role `principal`,
topic `goal`, its `text` the hypothesis word for word and nothing else. What Symposium's
`ResearchGoal` and the principal's charter ask a goal to state, its scope, what would count as
success and that a bounded negative is a complete result, it states in its `description`. It
carries these properties:

| Property | Value |
|---|---|
| `skill` | `symposium-curate-data` |
| `mode` | `curate_data` |
| `short_name` | the goal short name: `goal_short_name_default` in `/symposium publishing status` |

**Every other artifact names that goal alone in `serves_goals`**: each `ScientificPublication`,
its passages and tables, its Argument, and the corpus index.

**Every artifact is named `<account>_<role>_<short name>_<topic>_v<N>`**, as Symposium names
artifacts, with the goal short name as `<short name>` and the topics `RECORD.md` fixes; `_v2` is a
correction that supersedes `_v1`.

**A source held in the reuse goals' graphs is cited by address**, where the run reuses, and not
published again.

**The corpus index is the last artifact.** One `Data` artifact, publishing role `importer`, topic
`corpus_index`, whose `inputs` name every source of the corpus by address — those this run
published, and, with reuse, those it reused — with the tables `sources` and `coverage` that `RECORD.md` sets
out. A goal's graph is what serves the goal and what those artifacts cite, so through the index
the goal's graph is exactly the corpus, reused sources included.

## Step 1 — Read the hypothesis

A hypothesis states all three clauses: `If [Cause], then [Effect], because [Rationale]`.

Where one is missing, say which, and work with the user to state it. The rationale is the one
people leave out, and it is the clause that decides what a third of the search looks for.

Then decompose each clause into **facets** — entities, methods, populations, outcomes. These are
the run's vocabulary: every query is built from them, every source is scored against them, and the
threshold that bounds traversal is measured in them.

**Show the user the facets before searching anything.** A wrong facet is cheap to fix now and
expensive after forty sources have been gathered around it.

## Step 2 — Agree the scale

Two numbers, and they are the only knobs a user turns.

**Say what each number counts, in the user's words, before naming it.** *Origin* and *source* are
this document's vocabulary, and the scale question is where a user meets them for the first time.
A label on its own tells them what the number is called rather than what it does, and a figure
nobody understands is a figure nobody changes. So lead with the plain description and keep the
term as a parenthetical.

**Max Origins** — the works the search keeps as its best direct answers to the hypothesis, and the
starting points everything else grows out from. The search turns up hundreds of candidates; this
is how many of the strongest it holds on to. More of them reach into parts of the literature that
cite nobody in common; fewer give a tighter, deeper cluster around the strongest work. Default
**10**.

**Max Sources** — the size of the finished corpus: every work that reaches the review table (as
[`CURATING.md`](reference/CURATING.md#the-review-display) sets it out) and the record. It is the origins plus everything one citation hop away that scored high enough to
keep, after duplicates collapse. It is the budget for everything downstream, since each source is
fetched, triaged, shown as a row, and published. Default **40**.

Put both with what they cost — roughly how long the run takes, and how many rows the user will
read. Something along these lines, adapted to the hypothesis in hand:

> Two numbers set how wide this runs.
>
> **Starting papers (Max Origins)** — the strongest direct answers to your hypothesis. I search
> outward from these. Default 10.
>
> **Total papers (Max Sources)** — how big the finished corpus gets: those starting papers plus
> the ones their citations lead to. Each becomes a row you review and a set of artifacts in the
> record. Default 40 — about 40 rows to read, and a few hundred submissions to publish.

Start searching once they answer, whether they took the defaults or named their own.

**Steps 3 to 6 are each done by their document, read in full when the step starts.** The line under
each link says what the step is for, not how it is done, and a step done from that line alone is
not done.

## Step 3 — Search

→ **[reference/SEARCHING.md](reference/SEARCHING.md)**

Four query families out of the three clauses, each calibrated before it is spent. The best hits
across all four become the origins.

## Step 4 — Expand one hop

→ **[reference/TRAVERSING.md](reference/TRAVERSING.md)**

Backward, forward and sideways from the origins, with the origin threshold as the hop's
definition. Every work beyond the origins comes from that hop.

**Read `TRAVERSING.md` in full before the first citation call.** How each direction is read from
a citation index, how co-citations are counted and how the origin threshold scores a candidate are
set there, and a hop run without it is not the hop.

## Step 5 — Settle access

→ **[reference/ACCESS.md](reference/ACCESS.md)**

Descend the ladder for each source, triage what comes back, and leave each one carrying a status
and a note.

**Step 5 ends when every source carries the status and note `ACCESS.md` gives it.** No source is
left to fetch after the review; step 6 starts only then.

## Step 6 — Curate, and review with the user

→ **[reference/CURATING.md](reference/CURATING.md)**

Identity, retraction status, independence and coverage. Then the review loop: a table of every
source with its status, which the user works over row by row until they approve it.

**Read `CURATING.md` in full before drawing the review table.** Its header row and its
**Coverage** synopsis are fixed there, and a table drawn without it is not the review table.

Nothing is published before they do.

## Step 7 — Hand the corpus to Symposium

The community defines how a source becomes artifacts — completely, in its own documents. Naming
its concepts here is what makes this step legible; it is not a substitute for going and reading
them. So:

**1. Say what you are doing, and let the community's documents answer.** You are acting as a
**Member of this community**, **publishing artifacts into its record**, in the **`importer`
publishing role**: importing outside material so the community can ground on it, and extracting
the arguments the sources make.

**2. Read, before building anything:** the **operating instructions for a Member**; the
**charter of the `importer` publishing role**; the **standing policies** on what may be embedded
from a source and on what a rendering may change on the way in; and the **procedure for
extracting a paper's argument**. Follow every onward reference they make. They route to each
other, and the one furthest down the chain carries the rules you are most likely to break.

**3. Check you arrived.** Progressive disclosure fails quietly: an agent reads the first document,
feels oriented, and starts building. So before you build, say in your own words:

| What you must be able to say | Which means you reached |
|---|---|
| what an Artifact, an Assertion, a Ground and an Assumption are, and how one artifact addresses another | the specification |
| what the importer may publish, what `import_method` has to state, and what the role does where a source resists preservation | the importer's charter |
| why extraction is two acts, which one comes first, and what happens between them | the extraction procedure |
| what may be embedded from a source, and what stays behind a `download` | the embedding policy |
| what a rendering may change on the way in | the fidelity policy |

Where you cannot say one of them, you have read too little: go back and find what covers that
topic. None of it is restated here, and where this skill and the community's own documents
disagree, **the community's documents are right.**

**4. Sync; on resuming, read only this goal's own artifacts.** What this run already published
is carried on, not published again. With reuse, look each source up in the reuse goals' graphs
first.

**5. Build, for each source:** the `ScientificPublication`, the passages and tables that carry
every result bearing on the hypothesis, and the Argument extracted from it, each named and carrying
the properties [reference/RECORD.md](reference/RECORD.md) fixes. Every derived artifact cites the
publication **by its address** rather than repeating its location. All of it under
`--role importer`.

What may be taken from the source on the way in is
**[reference/TAKING.md](reference/TAKING.md)**: measurements are observations of the world and are
rendered as recorded; sentences are authored expression and are taken as bounded, attributed
quotations; everything derived is written in your own words. It also says how much to take —
every result that bears on a clause, the contrary ones included, because whoever evaluates the
hypothesis against this record has only what was taken — and how to render a source that arrived
as plain HTML or a flat PDF.

**6. Publish into the record**, through Symposium's `publishing` commands, as the member, each
artifact with `/symposium publishing publish --skill symposium-curate-data --publisher-handle
<member> --role <role> <artifact.json>`. Validate each before submitting it. First activate the
step `open_goal`: the gate is started where it runs on this host, and the goal is submitted under
`principal` and accepted. Then, at `ready`, publish the sources under `importer`, the corpus
index last; once it is accepted, run `/symposium publishing finish --skill symposium-curate-data
--publisher-handle <member>`.

An artifact published under the wrong handle conforms perfectly; what it carries is a false
statement about who brought the material in, in a record that cannot withdraw it. So every
submission names the member, as recorded in `run.json`.

**Read each decision by the artifact's name.** Accepted, the artifact is in the publishing
context's copy of the record after a sync. Rejected, it is among the gate's replies to that
context, which Symposium lists in full on request, each with the artifact it is about. What the
gate will find, the publishing check finds first: validate before submitting and read its
findings there.

### Publishing is the long part

Each source becomes several artifacts, and a derived artifact cannot be submitted until the
publication it cites has been accepted. So **within a source the order is fixed**: the
publication, then its passages and tables, then its Argument, each after the gate has accepted
what it cites. **Across sources nothing waits**: forty sources is a few hundred submissions and a
great deal of judgment — passage selection, an Argument, two method properties, each written
fresh.

**Where the environment has sub-agents, publish sources side by side.** Give each sub-agent a
few sources, the member's handle as recorded, the `importer` publishing role, the goal's name for
`serves_goals`, the artifact names it owns, and `reference/RECORD.md`. It builds, validates and publishes its sources in
order with `publishing publish`, and returns a file per source saying what was accepted. You
record those in the working file. One sub-agent
to a source: two working one source publish the same name twice, and the second is refused.

The risk is not failure but decay. An agent forty sources deep settles into a template, and a
templated Argument is the defect this skill exists to avoid, arrived at by exhaustion. A fresh
sub-agent per handful of sources is also the remedy for that.

**So publish incrementally.** Record each published source in the working file as it lands. A run
that stops resumes from there. Tell the user at the approval stop that this is the long part and
can be taken in sittings — quality per source is the point; finishing the list in one sitting is
not.

### Correcting something already published

Where an artifact this run already published turns out to be wrong, the correction is yours to
make, under the test below. The record expects a Member to correct a defect in their own work, and
a run of forty sources that stopped to ask about each one would spend the user's attention on the
part of the decision that needs none.

The case that warrants it is a defect anyone can settle by looking: a count that the file does not
bear out, a quotation that is not in the source, an address that points at the wrong publication.
The case that does not is improvement — a better rationale, a cleaner Assertion, an early source
brought into line with the shape the later ones took. That second case is the one that will tempt
you, and it arrives late: thirty sources in, the first five read as apprentice work. They are the
record of what this run published at the time, and leaving them is what makes the later ones mean
something.

**The test is whether two quotes settle it.** Put what the artifact states beside what the source
says. Where the mismatch is visible in the pair, it is a defect: supersede it, write the rationale
for the record's readers rather than for the run — what the earlier artifact got wrong and what
this one does about it — and go on. Where settling it would take a judgment instead, whether a
passage really carries the Assertion, whether the scope is drawn wider than the evidence, it is not
a defect and superseding is the wrong instrument. That is a disagreement the record settles with an
Argument, made by someone who means to make it. Leave the artifact as published and record it under
*Loose ends*.

**So where it is improvement, the artifact stands as published and the run goes on to the next
source.** There is no second rendering of a source this run has already published — one source is
one publication, and a better version of an Argument alongside the first reads as two. Where what
changed is how you are working rather than how well, the later sources carry it and the closing
report says so under *Corrections and departures*.

**The second time the same defect appears, stop and tell the user.** One is a slip. Two of a kind
is a method that is wrong, and then the artifacts that need attention include the ones you have not
rechecked and the ones you have not published yet. Correcting each in place as you meet it hides
the one thing the user needs to see. Say what the defect is, where it has turned up, and what it
implies for the rest of the run, and let them decide how far back it reaches.

Every supersession, with its reason, goes in **Corrections and departures** in the closing report.

### When it is done: the closing report

→ **[reference/CLOSING-REPORT.md](reference/CLOSING-REPORT.md)**

One report, six sections, the same shape every run. Fill the skeleton it carries rather than
composing one.

### If the gate refuses

Report what the gate said, and stop there. What to change is the user's decision: amending an
artifact to satisfy a finding, or resubmitting it, is a judgment about the record, and a record
cannot withdraw what it has accepted.

## Where this stops and asks

Four places:

1. **The community**, at the goal-chooser call site, before anything is searched.
2. **"Reuse existing data?"**, right after, and where the answer is yes, the curations to reuse
   from, at `curate_data.reuse`.
3. **The scale**, in step 2, before anything is searched.
4. **The review table**, in step 6, as
   [`CURATING.md`](reference/CURATING.md#the-review-display) sets it out, before any of the
   corpus becomes artifacts.

## On scripts

This skill is prose. Code written in the moment — paginating an index, folding DOI case over a few
hundred rows, diffing two lists — is ordinary work; write it, use it, discard it.

A script that *decides* something is a different matter. Where you find yourself writing one that
selects passages, judges a source primary or secondary, or settles what an Argument claims, stop:
that judgment belongs to the community's own procedures and policies, read in step 7, and
compiling it into code replaces their reasoning with your guess at it.
