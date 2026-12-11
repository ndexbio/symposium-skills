# What a curation publishes

Every run publishes the same artifacts, under the same names, with the same properties and tables
inside them. A reader of the record, an evaluation and a later curation then find each thing by
its name rather than by reading descriptions.

This document fixes what must be there and what it is called. It does not limit what more a run
says: extra properties, extra columns and the wording of every description and `import_method`
are the run's own. Where it and another document of this skill disagree on a name, this one is
right. How each artifact type is built is the community's documents' to say — the importer's
charter, the procedure for extracting a paper's argument, and the policies on embedding and on
import fidelity ([SKILL.md](../SKILL.md), step 7). Which type each curation structure becomes,
its name, and what is always in it, is this document's.

## What a run reads while it builds the record

A run's data is the sources it retrieves, the artifacts it builds for its own goal, in its run
folder, and, where the user said yes to reuse, its input set: the composite graph `goal-chooser
graph` gives for every goal the user chose at `curate_data.reuse` ([SKILL.md](../SKILL.md)).
Without reuse it has no input set, and reads no record copy at all.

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

- `<account>` and `<role>`: the member who publishes, and the publishing role.
- `<short name>`: the goal short name, `goal_short_name_default` in
  `/symposium publishing status --skill symposium-curate-data`.
- `<topic>`: fixed below for every artifact. `<key>` names a source: the first author's surname,
  the year and two words of its subject, lowercase and joined by underscores —
  `smith_2021_fxr_bile`. Every artifact of one source carries the same key.
- `_v<N>`: `_v1`, then a correction as `_v2` that supersedes it. A run supersedes only artifacts it
  published itself.

Within an artifact, a table held in a property is reached through a Content named
`<property>_csv`.

How each artifact is sized when published is [size_classes.json](size_classes.json), under the
rules of Symposium's `reference/SIZING.md`. Everything this skill publishes is content a Ground
cites, or an extracted Argument, so nothing is moved to a file: an artifact over the size the
community's embedding policy asks review at is refused when published, to be narrowed to the
passages or the rows that bear on the hypothesis.

## The artifacts

| Artifact | Type | Role | Topic | Always there |
|---|---|---|---|---|
| Goal | `ResearchGoal` | `principal` | `goal` | `text`, the hypothesis word for word and nothing else; `description`, the scope, what would count as success and that a bounded negative is a complete result; `skill: symposium-curate-data`, `mode: curate_data`, `short_name` (the goal short name) |
| Source | `ScientificPublication`, as the importer's charter sets out | `importer` | `pub_<key>` | `identifier`, `source_kind`, `licence`, `retraction_status`, `access`; a `download` Content carrying its canonical location; where retrieved, a Content for the copy read, carrying that copy's location and `sha256`, or, for a file the user supplied, its name and `sha256` in `import_method` |
| Passages | `Data` with a groundable `text_span`, as the extraction procedure sets out | `importer` | `passages_<key>` | its publication by address, `@<name>`, in `import_method` |
| Table | `Data` with a groundable `csv`, as the import-fidelity policy sets out | `importer` | `table_<key>` | its publication by address, `@<name>`, in `import_method` |
| Deposited dataset | `Data`, located at its deposit | `importer` | `data_<key>` | `identifier` |
| Extracted Argument | `Argument`, `extracted_from` the publication | `importer` | `arg_<key>` | `clauses`, `genre: finding` |
| Corpus index | `Data`, published last | `importer` | `corpus_index` | `inputs` naming every source; the tables `sources` and `coverage` |

A source with more than one table bearing on the hypothesis takes a word after its key:
`table_<key>_<word>`.

## The values

| Property | Values |
|---|---|
| `identifier` | `doi:<doi>`, `pmid:<pmid>`, the deposit's accession as the repository writes it, or `<scheme>:<id>` where the work has neither a DOI nor a PMID (`arxiv:2301.00001`) |
| `source_kind` | `primary_research`, `review`, `preprint`, `dataset` |
| `licence` | the licence found during curation, as the source states it, or `none found` |
| `retraction_status` | `none`, `retracted`, `corrected`, `expression_of_concern` |
| `access` | `retrieved`, `citation_only` |
| `clauses` | a list drawn from `cause`, `effect`, `rationale`: the clauses the Argument bears on |

## The corpus index

The run's last artifact. Its `inputs` name every source of the corpus by address — those this run
published, and, where the run reuses, those it reused — so the goal's graph holds every source,
and the goal's graph is the corpus.

**Table `sources`**, one row per input, in this column order. "As on the source" is the source's
own property where this run published it, and what curation found for a source it reused:

| Column | Holds |
|---|---|
| `address` | the source by address, as a link: `[<key>](@<name>)` |
| `identifier` | as on the source |
| `title` | the work's title |
| `source_kind` | as on the source |
| `clauses` | the clauses it bears on, joined by `;` |
| `independence_group` | its independence group from curation |
| `retraction_status` | as on the source |
| `access` | as on the source |
| `status` | its row's status in the approved review table |
| `reached_by` | how curation reached it: `origin`, or the link its review-table row's Note names, as the hop's direction and the origins it came from by address, joined by `;`: `backward @<name>`, `forward @<name>`, `sideways @<name>;@<name>`; a hub, `backward` from each origin citing it |

**Table `coverage`**, one row per clause (`cause`, `effect`, `rationale`):

| Column | Holds |
|---|---|
| `clause` | the clause |
| `sources` | the number of `sources` rows bearing on it |
| `retrieved` | of those, the number whose `access` is `retrieved` |

Each is held as CSV text in its property and reached through `sources_csv` and `coverage_csv`.
