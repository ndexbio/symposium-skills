# Interpret: what it gathers, what it reads, where it stops

Interpret takes one or more analyses that library communities hold and publishes their biological
interpretation into one community. What all modes share — finding this skill's work, one goal per
run, keeping the run, publishing on approval, closing — is in [SKILL.md](../SKILL.md); this
document holds what is interpret's own.

## What interpret gathers

Each community and goal is captured at a call site, in this order ([SKILL.md](../SKILL.md),
"Finding this skill's work in a community"), and read back with `/symposium goal-chooser
response`.

1. **The analyses**, at `interpret.analyses`: one or more `analyze` goals, in one or more
   communities. Record each as an entry of `analysis_sources`: its community, its goal, and the
   data-server location of its `technical_report` ([RECORD.md](RECORD.md)).
2. **The interpretation community**, at `interpret.output`: any community this machine can publish
   to — a library itself, another holding analyses or interpretations, an empty one — or one to be
   created. Where it is to be created, found and join it, as Symposium documents. Then settle with
   the user where its gate runs, and run `/symposium publishing start --skill
   symposium-metabolomics --community <interpretation community> --goal-name-property short_name
   (--gate-handle <h> | --no-gate) --size-classes <skill>/reference/size_classes.json`, which
   checks that the goal short name is free there; where it
   is taken, ask the user for another, suggesting one, and run it again with
   `--goal-short-name <n>`.
3. **"When publishing, reuse literature already published in Symposium?"**, right after
   `interpret.output` is captured; record the answer in `run.json`. It sets the levels of
   `interpret.output` ([SKILL.md](../SKILL.md), "Finding this skill's work in a community"):
   - **No:** `interpret.literature` is skipped, `literature_sources` is empty, and the run is at
     Open Read and Captured Publish: its artifacts cite only its own goal and the chosen
     analyses, and every paper is searched for and published fresh.
   - **Yes:** the literature communities, at `interpret.literature`, with the community
     `interpret.output` captured entered already: each paper is looked for first among the
     literature those interpretations hold, before any search; adding another community uses the
     literature of all its interpretations, or of the ones the user picks from its list. Record
     `literature_sources` from the response: `community` for a community whose goals were all
     taken, `community:goal` for each goal chosen ([RECORD.md](RECORD.md)). Chosen goals keep
     the run at Captured Publish; a community taken whole puts it at Unbounded Publish.
4. **The question.** It is what the user said when asking for interpretation. Where that states
   none and one analysis was chosen, that analysis's question stands; with several, ask for it.
   Either way, confirm it before starting.

Then check that the run is new ([SKILL.md](../SKILL.md), "A run is new, or it is said to exist
already") and record everything in `run.json`. The run's goal is opened in the interpretation
community on approval ([SKILL.md](../SKILL.md), "A mode works in its folder, and publishes on
approval").

## What interpret reads

Interpret's input is not a choice: `interpret.analyses` runs at Open Read, with no question to the
user. It reads:

1. **The chosen analyses** — the set `/symposium goal-chooser graph --skill
   symposium-metabolomics --call-site interpret.analyses` gives, read by iterating over it, as
   Symposium sets out for reading an input set. Every table, number, procedure and file used as
   analysis data is in it; each fact is kept with the analysis it comes from.
2. **With reuse, the literature cache** — the `ScientificPublication` artifacts in the set
   `goal-chooser graph --call-site interpret.literature --type ScientificPublication` gives, used
   as a cache by DOI: each paper is looked up there by its DOI, a search of that set.

## Where interpret publishes

Everything interpret finds or makes — literature, data it fetches, the analyses a hypothesis calls
for, findings, conjectures, the report — is published in the interpretation community and serves
the interpretation goal alone. The analyses are only read: nothing published serves them, and
where the interpretation community is not a library, nothing at all is published in that library.
Where the run shows that something an analysis published is wrong, the correction is the run's
own finding, and its report names the artifact it corrects.

## Citing the analyses

A Ground cites an address in its own record. Where an analysis is in the interpretation community,
a Ground cites the analysis's embedded tables directly. Every other table a finding or an analysis
uses — one the analysis holds as a file, or one in another community — is brought in as a
**pointer**, as [RECORD.md](RECORD.md), "Pointers", sets out. Copy by script, and compare the copy
with its source before submitting. A table or a report body the analysis holds as a file is found
as its `<part>_download` Content and fetched as Symposium's `reference/SIZING.md`, "Reading", sets
out; read either form. A pointer copies only the rows a finding turns on: one that would copy a
whole large table is refused when published.

## Literature

Interpret searches the literature as [INTERPRET.md, "Literature Interrogation"](INTERPRET.md#11-literature-interrogation)
sets out, in the course of the work. For each source a finding needs:

1. **The run's own community holds it** in its literature cache (the same DOI; without one, the
   same PMID or location): cite it.
2. **Another literature community holds it:** bring it in as a pointer ([RECORD.md](RECORD.md),
   "Pointers").
3. **No cache holds it:** publish it, as the community's documents set out for a published source
   — the source's own words, never a paraphrase — and wait for the gate to accept it before any
   finding cites it. Sync immediately before publishing it.

A paper with no identifier, or a preprint and its published version, can leave two artifacts for
one thing; where you find such a pair, cite the earlier, and name the pair in the report.

## Several analyses

Each analysis is interpreted on its own data first, and claims across analyses follow
[INTERPRET.md, "Interpreting Several Analyses"](INTERPRET.md#26a-interpreting-several-analyses). The report lists every analysis it
drew on ([REPORT.md](REPORT.md), "Analysis sources").

## On resuming

Sync the communities in `analysis_sources`. Where an analysis has since been superseded, tell the
user and ask whether to carry on from the one the run started on or start again from the newer
one; the newer one is captured again at `interpret.analyses`.

## Where interpret stops and asks

1. **Intake**: the analyses, the interpretation community, whether to reuse published literature
   (and with yes, the literature communities), the question, and the defaults ([INTERPRET.md, "Intake and Standing Preferences"](INTERPRET.md#3a-intake-and-standing-preferences)).
2. **The pattern checkpoint**: every pattern evaluated, and the choice of what to pursue.
3. **Each group of further analyses**, before it runs.
4. **The draft reports.**
5. **What leaves this machine**, before publishing: a stop of its own, after the draft is
   approved, since approving the draft is not approval to publish
   ([REPORT.md, "The order"](REPORT.md#22-the-order)).

These are interpret's only stops. A paper that cannot be fully accessed is put to the user at the
next of them, with its link, asking for a copy
([INTERPRET.md, "Literature Interrogation"](INTERPRET.md#11-literature-interrogation)); until one
comes, it is cited at the access level reached. Everything else is yours to decide by these
documents, carrying on and saying what you decided at the next stop and in the reports.

## Carry out interpret

1. → **[INTERPRET.md, "Sections"](INTERPRET.md#sections)** — read the analyses, evaluate every
   emerging pattern, stop for the user to choose, then pursue, challenge and refine. Read each
   section whole at the point that list gives.
2. → **[REPORT.md](REPORT.md)** — the main and the full report, and how the mode concludes.
