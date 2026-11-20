# Interpret: what it gathers, what it reads, where it stops

Interpret takes one or more analyses that library communities hold and publishes their biological
interpretation into one community. What all modes share — finding this skill's work, one goal per
run, keeping the run, publishing on approval, closing — is in [SKILL.md](../SKILL.md); this
document holds what is interpret's own.

## What interpret gathers

Each is chosen with the prompt in [SKILL.md](../SKILL.md), "Finding this skill's work in a
community", using the row named.

1. **The analyses** (row "interpret: its analyses"): a community, then one or more of its
   `analyze` goals, then whether there is another community. At least one analysis is required.
   Where a community lists one analysis, say it is the one used; where it lists none, say so and
   offer another community or a new analyze. Any access that reads a library will do. Record each
   as an entry of `analysis_sources`: its community, its goal, and the data-server location of its
   `technical_report` ([RECORD.md](RECORD.md)).
2. **The interpretation community** (row "interpret: where it publishes"), and a member of it who
   can publish: any community this machine can publish to — a library itself, another holding
   analyses or interpretations, an empty one — or a new one. For a new one, founding it and joining
   it are paths Symposium documents.
3. **The literature communities** (row "interpret: literature communities"). It starts as one
   entry: the community the run publishes to. Show it, and tell the user, in plain words: by
   default each paper is looked for first among the literature this community's interpretations
   already hold, before any search; removing that entry means no cache, so every paper is searched
   for and published fresh; adding another community uses the literature of all its
   interpretations, or of the ones the user picks from its list. Record the list as
   `literature_sources`, each entry `community` or `community:goal` ([RECORD.md](RECORD.md)).
4. **The question.** It is what the user said when asking for interpretation. Where that states
   none and one analysis was chosen, that analysis's question stands; with several, ask for it.
   Either way, confirm it before starting.

Then check that the run is new ([SKILL.md](../SKILL.md), "A run is new, or it is said to exist
already"), and record everything in the working file.

## What interpret reads

Only two things, so no earlier interpretation can steer this one:

1. **The chosen analyses' graphs** — have Symposium give them, for the goals in
   `analysis_sources`. Every table, number, procedure and file used as analysis data is in them;
   each fact is kept with the analysis it comes from.
2. **The literature in its literature communities** — the `ScientificPublication` artifacts in the
   graphs of the interpretation goals each entry names (every `interpret` goal of a community
   given alone), used as a cache by DOI.

Nothing else in any community: no other interpretation's findings, conjectures, analyses, pointers
or reports, not another analysis of the same task, not a table whose name looks right. Where
something the interpretation needs is not in what it may read, say so to the user; do not look
for it elsewhere.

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
with its source before submitting.

## Literature

Interpret searches the literature as [INTERPRET.md](INTERPRET.md), "Literature Interrogation",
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
[INTERPRET.md](INTERPRET.md), "Interpreting Several Analyses". The report lists every analysis it
drew on ([REPORT.md](REPORT.md), "Analysis sources").

## On resuming

Sync the communities in `analysis_sources`. Where an analysis has since been superseded, tell the
user and ask whether to carry on from the one the run started on or start again from the newer
one.

## Where interpret stops and asks

1. **Intake**: the analyses, the interpretation community, the literature communities, the
   question, and the defaults ([INTERPRET.md](INTERPRET.md), "Intake and Standing Preferences").
2. **The pattern checkpoint**: every pattern evaluated, and the choice of what to pursue.
3. **Each group of further analyses**, before it runs.
4. **The draft reports.**
5. **What leaves this machine**, before publishing.

## Carry out interpret

1. → **[INTERPRET.md](INTERPRET.md)** — read the analyses, evaluate every emerging pattern, stop
   for the user to choose, then pursue, challenge and refine.
2. → **[REPORT.md](REPORT.md)** — the main and the full report, and how the mode concludes.
