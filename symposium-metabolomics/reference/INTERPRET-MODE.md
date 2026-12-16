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

A Ground cites an address in its own record. Every table a finding or an analysis cites — of an
analysis in this community or another, this run's own analyses included, embedded or held as a
file — is brought in as a **pointer**, as [RECORD.md](RECORD.md), "Pointers", sets out. The
pointers are built from the approved drafts, so each holds every row they cite, and are published
after the tables they copy and before the findings. A link to a table addresses its artifact,
`@<artifact>`, naming its rows in the text (Symposium's `reference/SIZING.md`, "Links"). Copy by script, and compare the copy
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

INTERPRET.md and REPORT.md are each read a section at a time, never whole: no tool returns either
whole, and a read that is too large is cut off without notice. Read a section from its heading to
the line before the next top-level heading (`# `), with the Read tool's offset and limit;
`grep -n '^# ' <document>` lists the headings and their lines. Read each section linked below
whole, at the step that names it. A step is left out only for a reason its own section gives, and
the reports name it with that reason.

1. **Before intake**, the rules that apply to every response: [INTERPRET.md, "Operating Rules (read first)"](INTERPRET.md#0-operating-rules-read-first), [INTERPRET.md, "Scope"](INTERPRET.md#1-scope), [INTERPRET.md, "Core Principles"](INTERPRET.md#2-core-principles), [INTERPRET.md, "Evidence Hierarchy"](INTERPRET.md#21-evidence-hierarchy), [INTERPRET.md, "Pattern-Level Biological Reasoning"](INTERPRET.md#22-pattern-level-biological-reasoning), [INTERPRET.md, "Evidence and Provenance"](INTERPRET.md#23-evidence-and-provenance), [INTERPRET.md, "Confidence and Language"](INTERPRET.md#24-confidence-and-language), [INTERPRET.md, "Response Structure (every response and report)"](INTERPRET.md#24a-response-structure-every-response-and-report), [INTERPRET.md, "Key Figures in Chat"](INTERPRET.md#24b-key-figures-in-chat), [INTERPRET.md, "Biological Pattern Versus Mechanistic Claim Versus Biological Impact"](INTERPRET.md#25-biological-pattern-versus-mechanistic-claim-versus-biological-impact), [INTERPRET.md, "Negative and Contradictory Evidence"](INTERPRET.md#27-negative-and-contradictory-evidence), [INTERPRET.md, "What the Skill Should Add Beyond Conventional Analysis"](INTERPRET.md#30-what-the-skill-should-add-beyond-conventional-analysis), [INTERPRET.md, "Final Interpretation Principles"](INTERPRET.md#37-final-interpretation-principles). Then
   [INTERPRET.md, "Inputs"](INTERPRET.md#3-inputs) and [INTERPRET.md, "Intake and Standing Preferences"](INTERPRET.md#3a-intake-and-standing-preferences).
2. **Read the analyses**: [INTERPRET.md, "Reading the Analysis"](INTERPRET.md#4-reading-the-analysis), [INTERPRET.md, "Filter-Loss Review"](INTERPRET.md#4a-filter-loss-review) and [INTERPRET.md, "Core Iterative Workflow"](INTERPRET.md#5-core-iterative-workflow).
3. **The pattern scan**: [INTERPRET.md, "Step 1 — Identify Interesting Signals"](INTERPRET.md#6-step-1--identify-interesting-signals), [INTERPRET.md, "Evidence Tiers Beyond FDR"](INTERPRET.md#6a-evidence-tiers-beyond-fdr),
   [INTERPRET.md, "Multi-Level Class Analysis"](INTERPRET.md#7a-multi-level-class-analysis), [INTERPRET.md, "Phase 1 — Emerging Patterns Checkpoint"](INTERPRET.md#5a-phase-1--emerging-patterns-checkpoint),
   [INTERPRET.md, "Molecular-Network Discovery Questions (asked against the question)"](INTERPRET.md#5b-molecular-network-discovery-questions-asked-against-the-question), and, for the search
   for the study's own publications that the scan includes, [INTERPRET.md, "Literature Interrogation"](INTERPRET.md#11-literature-interrogation). Then
   **check the scan is whole**: `python3 -I <skill>/scripts/check_scan.py <run folder>` prints
   `complete` for its tables, `class_levels.csv` and `study_search.csv` before the checkpoint is shown. Then stop for the user to choose.
4. **Pursue, challenge and refine** the chosen patterns: [INTERPRET.md, "Step 2 — Search for Coordinated Patterns"](INTERPRET.md#7-step-2--search-for-coordinated-patterns), [INTERPRET.md, "Step 3 — Interrogate the FBMN"](INTERPRET.md#8-step-3--interrogate-the-fbmn), [INTERPRET.md, "Step 4 — Generate Biological Hypotheses"](INTERPRET.md#9-step-4--generate-biological-hypotheses), [INTERPRET.md, "Hypothesis Categories"](INTERPRET.md#10-hypothesis-categories), [INTERPRET.md, "Repository-Level Context"](INTERPRET.md#12-repository-level-context), [INTERPRET.md, "Hypothesis Expansion"](INTERPRET.md#17-hypothesis-expansion), [INTERPRET.md, "Hypothesis Challenge"](INTERPRET.md#18-hypothesis-challenge), [INTERPRET.md, "Iterative Investigation and Hypothesis Queue"](INTERPRET.md#19-iterative-investigation-and-hypothesis-queue), [INTERPRET.md, "Prioritization"](INTERPRET.md#29-prioritization), [INTERPRET.md, "Stopping Criteria"](INTERPRET.md#28-stopping-criteria).
5. **When the situation arises**:
   - Information the analysis did not publish: [INTERPRET.md, "Additional Analysis Requests"](INTERPRET.md#13-additional-analysis-requests), [INTERPRET.md, "Additional Analysis Proposal Protocol"](INTERPRET.md#14-additional-analysis-proposal-protocol), [INTERPRET.md, "Executing an Approved Additional Analysis"](INTERPRET.md#15-executing-an-approved-additional-analysis), [INTERPRET.md, "Analysis → Interpretation Loop"](INTERPRET.md#16-analysis--interpretation-loop) and [INTERPRET.md, "When to Return to the Analytical Layer"](INTERPRET.md#20-when-to-return-to-the-analytical-layer)
   - A finding that needs diet or medication information: [INTERPRET.md, "Dietary Intake and Medication Information Gaps"](INTERPRET.md#13a-dietary-intake-and-medication-information-gaps)
   - A notable class: [INTERPRET.md, "Class Balance Score (proposed follow-up for notable classes)"](INTERPRET.md#13b-class-balance-score-proposed-follow-up-for-notable-classes)
   - A feature worth following outside this dataset: [INTERPRET.md, "Downstream Follow-Up Tools (MASST family, MassQL, Conjugated Metabolome Explorer)"](INTERPRET.md#13c-downstream-follow-up-tools-masst-family-massql-conjugated-metabolome-explorer)
   - More than one dataset or analysis: [INTERPRET.md, "Cross-Cohort Interpretation"](INTERPRET.md#26-cross-cohort-interpretation) and [INTERPRET.md, "Interpreting Several Analyses"](INTERPRET.md#26a-interpreting-several-analyses)
6. **The reports**: [INTERPRET.md, "Final Output"](INTERPRET.md#31-final-output), [INTERPRET.md, "Unannotated Feature Report"](INTERPRET.md#32-unannotated-feature-report), [INTERPRET.md, "Biological Pattern Summary"](INTERPRET.md#33-biological-pattern-summary), [INTERPRET.md, "Exploratory Hypotheses"](INTERPRET.md#34-exploratory-hypotheses), [INTERPRET.md, "Recommended Follow-Up"](INTERPRET.md#35-recommended-follow-up), [INTERPRET.md, "Human Review"](INTERPRET.md#36-human-review), [INTERPRET.md, "Conceptual Output"](INTERPRET.md#38-conceptual-output); then [REPORT.md, "Purpose"](REPORT.md#purpose), [REPORT.md, "Report Intake (ask once, at the beginning)"](REPORT.md#0a-report-intake-ask-once-at-the-beginning), [REPORT.md, "Two Reports"](REPORT.md#1-two-reports), [REPORT.md, "Section Pattern for Each Key Finding"](REPORT.md#6-section-pattern-for-each-key-finding), [REPORT.md, "Molecular-Network Discovery Questions Section (interpretation)"](REPORT.md#6a-molecular-network-discovery-questions-section-interpretation), [REPORT.md, "Emerging-Patterns Summary Section (interpretation)"](REPORT.md#6b-emerging-patterns-summary-section-interpretation), [REPORT.md, "Statistics Notation in Reports"](REPORT.md#5-statistics-notation-in-reports), [REPORT.md, "Interpretation Schematics"](REPORT.md#7-interpretation-schematics), [REPORT.md, "Interpretation Position Rules"](REPORT.md#8-interpretation-position-rules), [REPORT.md, "Brevity"](REPORT.md#9-brevity), [REPORT.md, "Sources and Access"](REPORT.md#10-sources-and-access), [REPORT.md, "Pre-Delivery Checklist (interpretation reports)"](REPORT.md#12-pre-delivery-checklist-interpretation-reports), and
   [REPORT.md, "How a Mode Concludes"](REPORT.md#2-how-a-mode-concludes) for publishing and closing.
