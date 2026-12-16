# What each mode publishes

Every run of a mode publishes the same artifacts, under the same names, with the same tables
inside them. A reader of the record, a later interpretation, the reuse table and a lab library
holding many runs then find each thing by its name rather than by reading descriptions.

This document fixes what must be there and what it is called. It does not limit what more a run
says: extra properties, extra columns and the wording of every description and procedure are the
run's own. Where it and another document of this skill disagree on a name, this one is right.
How each artifact type is built is Symposium's to say; which type each metabolomics structure
becomes, and how a composite structure is split across artifacts that cite one another, is this
document's.

## What a run reads while it builds the record

A run's data is its input set: the composite graph `goal-chooser graph` gives for every goal the
user chose at the run's read call sites ([SKILL.md](../SKILL.md), "Finding this skill's work in a
community"), and the artifacts the run builds for its own goal, in its run folder. The read call
sites are, for analyze, `analyze.reuse`, where the user said yes to reuse; for interpret,
`interpret.analyses` and `interpret.literature`; for a query, `query.analyses` and
`query.interpretations`. Analyze without reuse has no input set, and reads no record copy at
all.

The graph is an index of the set, not its content: an artifact in it is read by opening the
record-copy file the index names for it, and no other. A record copy is never listed, browsed or
searched as a folder, and no file in it that the index does not name is opened, for any purpose:
not a goal of an earlier run in the same community, not a goal the user did not choose, not an
artifact that came up earlier in the conversation for another purpose, and not an example of an
artifact's form. Opening such a file is reading it, whatever is done with it after. Symposium's
`reference/GOAL_ISOLATION.md` ("The run's data", "At every level") and `reference/GOAL_GRAPH.md`
("A run's input set") fix this; this skill restates none of their rules. For what a well-formed
artifact looks like, read Symposium's examples of correct and refused artifacts (its SKILL.md
routes "See what correct and refused artifacts look like" to them).

## Names

```
<account>_<role>_<short name>_<topic>_v<N>
```

- `<account>` and `<role>`: the publishing member and the publishing role, as Symposium sets out.
- `<short name>`: the goal short name, `goal_short_name_default` in the run's publishing state
  (`/symposium publishing status`): the run's short name, or another the user gave where that one
  is taken in the community. `publishing start` checks that no goal in the community carries it,
  and `publishing publish` that every artifact name carries it.
- `<topic>`: fixed below for every artifact. Where a topic carries a `<key>`, the key is lowercase
  words joined by underscores.
- `_v<N>`: `_v1`, then a correction as `_v2` that supersedes it. A run supersedes only artifacts
  it published itself.

An artifact's topic is the whole of its name after the first `_<short name>_` and before
`_v<N>`. [scripts/names.py](../scripts/names.py) reads a name's topic this way; the skill's scripts
and its rehearsal find every artifact by it, so a topic is never taken for another whose name
contains it.

Within an artifact, a table held in a property is reached through a Content named
`<property>_csv`; a file through a Content named `<name>_download`; a figure through
`<name>_figure_download`; the code an Analysis ran through `code_download`, the scripts that
stage ran.

Every file, figure, code bundle and user input file an artifact cites is stored by the run with
`/symposium data put` in the community's `files` collection, named and stored once as Symposium's
`reference/SIZING.md`, "Files", sets out: `<artifact name>.<content name>.<extension>`. It is
cited with the citation and `sha256` the store returned for that name, so each Content of each
artifact cites a file of its own.

How each artifact is sized when published is [size_classes.json](size_classes.json), under the
rules of Symposium's `reference/SIZING.md`. A table over its limit is moved by `publishing
publish` into a file and reached through `<property>_download` in place of `<property>_csv`; a
report's or a conjecture's body over its limit is moved the same way into `text_download`, and its
`text` becomes its summary. Every narrative artifact — each report and each conjecture — is built
with its summary file beside its artifact file, `<artifact name>.summary.md` beside
`<artifact name>.json` ("SIZING.md", "The summary"); the summary is never a property. Nothing else
of an artifact changes when it is published. A reader takes a table or a body in either form.

## The goal identifies the run

Each mode opens with one ResearchGoal, role `principal`, topic `goal`. Its `text` is the question
word for word and nothing else. What Symposium's `ResearchGoal` and the principal's charter ask a
goal to state, its scope, what would count as success and that a bounded negative is a complete
result, it states in its `description`. It carries these properties:

| Property | Analyze | Interpret |
|---|---|---|
| `skill` | `symposium-metabolomics` | `symposium-metabolomics` |
| `mode` | `analyze` | `interpret` |
| `short_name` | the goal short name | the goal short name |
| `task` | the GNPS2 task ID and host | the tasks of the analyses it interprets |
| `analysis_sources` | — | a list, one entry per analysis it interprets, each with `community`, `goal` (the `analyze` goal's name) and `technical_report` (that report's data-server location) |
| `literature_sources` | — | a list of the literature communities chosen, each `community` or `community:goal`; empty for no cache |

Every other artifact of the run names the goal in `serves_goals`, and that goal alone
([SKILL.md](../SKILL.md), "One goal per run").

These properties are how a run is found again: [SKILL.md](../SKILL.md), "Finding this skill's
work in a community", says how goals are listed and which artifacts belong to one.

## Analyze

Role `importer` for the imports, `analyst` for every Analysis and its outputs, `scout` for the
report.

### Imports

One Data artifact per input the analysis used, topic `input_<key>`. An input held at gnps2.org
cites its location there; a file the user supplied, which has no location of its own, is stored
with the community as "Names" sets out, and cited from the import's `download` Content. Those marked *always* are
imported by every analysis; a reused import is its link-back copy ([ANALYZE-MODE.md](ANALYZE-MODE.md), "Reuse"):

| Key | Input |
|---|---|
| `feature_table` | the task's quantification table, all features; *always* |
| `msms_spectra` | the consensus MS/MS spectra, the task's MGF; *always* |
| `network_pairs` | the network's filtered pairs list, where the task has a network |
| `library_hits` | the task's library annotations, where used |
| `gap_fill` | the gap-fill report, where used |
| `rt_bounds` | the per-sample retention-time bounds, where used |
| `task_parameters` | the task's status page: workflow, version, parameters; *always* |
| `<user file key>` | each file the user supplied, keyed by what it holds: `sample_metadata`, `curated_annotations`, `run_order`, `clinical_metadata` |

### Stages

One Analysis per stage, topic `analysis_<stage>`, its `procedure` stating the stage's block of
[ANALYZE.md, "What Each Stage Records"](ANALYZE.md#14-what-each-stage-records) and naming the section it carried out, as
`ANALYZE.md, "<heading>"`. Its outputs follow, each a Data artifact `produced_by` it. A stage the
reuse table reuses is published as a link-back copy, under the same topics ([ANALYZE-MODE.md](ANALYZE-MODE.md), "Reuse").

| Stage | Output topic | Tables (properties; files) |
|---|---|---|
| `qc_standards` | `data_qc_standards` | `internal_standards`, `qc_summary`; file `sample_table` |
| `merges` | `data_merges` | `counts`, `candidates`, `merge_map` (published empty when none was applied); file `review_sheets` |
| `batch` | `data_batch` | `check_summary`; `group_by_batch` (where run order and batch exist); files for the corrected tables, where corrected |
| `processing` | `data_processing` | `normalization_comparison`; files `filter_table`, `processed_filtered`, `processed_unfiltered` |
| `statistics` | `data_statistics` | `counts`; files `results`, `results_unfiltered` |
| `sensitivity` | `data_sensitivity` | `summary` |
| `multivariate` | `data_multivariate` | `summary` |
| `detection_rate` | `data_detection_rate` | `bins`, `cumulative`; file `per_feature` |
| `network_classes` | `data_network_classes` | `summary`, `family_sizes`, `families`, `delta_masses`, `composition`, `color_key`, `unclassified`; files `nodes`, `edges`, `class_assignments` |
| `removed_review` | `data_removed_review` | `flagged`, `added_back` |
| `followup_<key>` | `data_followup_<key>` | one per follow-up the user approved: `summary`; files as it needs |

Then the report, topic `technical_report`, a NonGroundable: it orients a reader, and nothing is
argued from it.

### The columns that are always there

| Table | Columns, by these names |
|---|---|
| `results` and `results_unfiltered` | `row_id`, `mz`, `rt_min`, `retained`, `added_back`, `removed_by`, `primary_log2fc`, `primary_p`, `primary_q`; and, where an over-time model ran, `group_beta`, `group_p`, `group_q`, `time_beta`, `time_p`, `time_q`, `interaction_beta`, `interaction_p`, `interaction_q`. `retained` is yes for a feature that passed the filters, and `added_back` is yes for a removed feature the review added back; the primary family is the features with either. `primary_*` is the primary comparison; `q` is within the primary family, empty for a feature outside it |
| `filter_table` | `row_id`, `retained`, `added_back`, `removed_by` |
| `bins`, `cumulative` | `bin`, `features`, `features_with_msms`, `features_with_library_match` |
| `summary` of `network_classes` | `item`, `value`, with the items `nodes`, `edges`, `families`, `singletons`, `msms_features`, `largest_family`, `delta_same_mass`, `delta_assigned`, `delta_unassigned` |
| `family_sizes` | `bin`, `families` |
| `delta_masses` | `label`, `mass`, `edges` (one row per label; the totals are items of `summary`) |
| `composition` | `class_group`, `fine_class`, `annotated`, `networked`, `tested`, `significant` |
| `candidates` | `row_id_a`, `row_id_b`, `class`, `decision` |
| `check_summary` | `item`, `value`, with the item `status`: `not possible`, `not needed`, `corrected` or `input already corrected` |

## Interpret

Role `importer` for pointers, `researcher` for additional analyses and findings, `hypothesize`
for conjectures, `scout` for the report.

| Artifact | Topic | Holds |
|---|---|---|
| ResearchGoal | `goal` | as above |
| Pointer to a table of an analysis | `pointer_<topic>`, the topic of the artifact whose table it copies; `pointer_<topic>_<table>` where the run copies more than one table of that artifact | the rows a finding or analysis turns on, reproduced exactly, as a property with a groundable `rows_csv` ("Pointers") |
| Literature source | `source_<key>` | a ScientificPublication: the source, as the community's documents set out; its authors and identifier; a pointer where it comes from another community's cache ("Pointers") |
| Data the run fetched | `data_<key>` | a Data artifact, as the community's documents set out |
| Pattern scan | `analysis_pattern_scan`, output `data_pattern_scan` | the Phase 1 scan as an Analysis; its output Data holds the table `patterns`, columns `pattern_id`, `theme`, `title`, `members`, `lower`, `higher`, `mean_log2fc`, `level`, `self_contained_p`, `competitive_p`, `tier`, `tag`, `verdict`, `meaning`, one row per pattern evaluated, and the file `pattern_members`, columns `pattern_id`, `row_id` |
| Additional analysis | `analysis_<key>`, output `data_<key>` | as for analyze |
| Finding | `finding_<key>` | an Argument, as "A finding" sets out; its schematic as `schematic_figure_download` |
| Conjecture | `conjecture_<key>` | a NonGroundable, with what would confirm it and what would refute it, built with its summary file beside it: the conjecture in a few sentences, linked to the patterns it rests on by the scan's artifact, naming the pattern ids |
| Report | `report` | a NonGroundable: the full report; the overview schematic as `overview_figure_download` |
| Main report | `main_report` | a NonGroundable, published once the full report is accepted: the main report's text, in the structure [REPORT.md](REPORT.md), "Two Reports", gives it, its statements linked to the record as the full report's are, each key finding ending "full report, section <number>: <title>", naming its section in the full report in plain words, and the full report linked once as `@<report>` |

## A finding

A finding carries one hypothesis of the run's hypothesis record ([INTERPRET.md, "Iterative Investigation and Hypothesis Queue"](INTERPRET.md#19-iterative-investigation-and-hypothesis-queue)) whole, in the Argument's own fields:

| Hypothesis record | Argument |
|---|---|
| the hypothesis, with its scope | the primary Assertion's `claim` and `scope` |
| its evidence state (PROPOSED, SUPPORTED_STATISTICALLY, UNTESTED, CONTRADICTED), evidence tier and tag | the properties `evidence_state`, `evidence_tier` and `tag` |
| the patterns it draws on | the property `patterns`: their `pattern_id`s in `data_pattern_scan`, at least one; an assessment names each pattern it checks |
| each piece of evidence, supporting or contradicting | a Ground citing the pointer or source that holds it, its rationale saying what it shows and which way |
| a literature source | a Ground citing the ScientificPublication, its rationale saying whether it supports or contradicts and whether full text or a summary was read |
| each alternative explanation | an Assumption that it does not explain the pattern, its rationale saying how far the data rule it out |
| remaining uncertainty | `rationale` |
| next investigation | the property `next_investigation` |
| additional analyses, with the user's approval and their result | the Grounds citing pointers to their outputs, and the property `additional_analyses`: their Analyses' addresses |

`evidence_state` is exactly one of the four; a result the data cannot settle, such as a time
effect confounded with plate, is UNTESTED.

`genre` is `finding` for a claim about the biology, and `assessment` for a claim about what the
data can support: a result that is inconclusive because two variables are confounded, a
comparison too small to test, a check of whether named confounders explain a pattern.

`<key>` for a finding, conjecture or pointer is a few words of what it is about: `finding_bile_acid_split`,
`pointer_data_statistics`, `source_hall_2024_bilirubin_reductase`.

## Pointers

A copy is published in the run's own community, serving the run's goal, with a link back. It is
one of two kinds: a **pointer**, `pointer_<topic>`, the copy of content a Ground needs; or analyze's
**link-back copy** of a reused import or stage, under that import's or stage's own topic
([ANALYZE-MODE.md](ANALYZE-MODE.md), "Reuse"), which holds the whole of it. A pointer copies a
table of an analysis in another community, a table of an analysis in the same community, this
run's own included, or a source found in another community's literature cache. A Ground cites the
pointer's copy, because a Ground cites only its own record. Each copy adds these to the
artifact it is; a link-back copy's content is the whole of its source:

1. **The content a finding needs, copied word for word** — the rows, or the passages — by script,
   and compared with the source before submitting. A pointer copies a table's rows or a source's
   passages, never a report's text: a number a report states is copied from the table the report
   links it to.
2. **A link back:** a `download` Content, not groundable, whose `location` is the source artifact
   at its data-server location, `<server>/v1/communities/<community>/artifacts/<artifact name>`,
   with how a reader with read access to that community fetches it, the Content's `description`
   naming the source's community and goal; or, for a pointer to a table in
   the same community, that artifact named in `inputs`. A link-back copy of a reused import or
   stage always links back by that `download` Content: its own `inputs` and `produced_by` name the
   run's copies.
3. **An `import_method`**, on a pointer and on a link-back copy of an import, naming the source
   artifact — its community and name — and what was taken. A link-back copy of a stage, its
   Analysis and its outputs, carries none: it is the analyst's work, published as the stage is,
   not an import.

Everything else about the artifact — its type (the source's type: `Data` for a table,
`ScientificPublication` for literature), its fields and its Contents — is as the community's
documents set out for that type.
