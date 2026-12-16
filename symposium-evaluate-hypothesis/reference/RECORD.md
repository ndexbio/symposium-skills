# What an evaluation publishes

Every run publishes the same artifacts, under the same names, with the same properties and tables
inside them. A reader of the record, a later evaluation and the rehearsal's checks then find each
thing by its name rather than by reading descriptions.

This document fixes what must be there and what it is called. It does not limit what more a run
says: extra properties, extra columns and the wording of every rationale, description and
`import_method` are the run's own. Where it and another document of this skill disagree on a name,
this one is right. How each artifact type is built is the community's documents' to say — the
charter of each publishing role, the specification's account of an Argument, the canonical form,
and the policies on embedding, fidelity and discourse ([SKILL.md](../SKILL.md), "How this work
reaches Symposium"). Which type each structure of the evaluation becomes, its name, and what is
always in it, is this document's.

## What a run reads while it builds the record

A run's data is its input set: the composite graph `goal-chooser graph` gives for every goal the
user chose at `hyp_eval.corpus` ([SKILL.md](../SKILL.md)), and the artifacts the run builds for
its own goal, in its run folder.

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
  `/symposium publishing status --skill symposium-evaluate-hypothesis`.
- `<topic>`: fixed below for every artifact. `<id>` is a claim's id in lowercase (`c3`); a defect report takes the id of the claim whose Argument or `items` rows hold the defect (`defect_c2`). `<key>`
  names a corpus source: the first author's surname, the year and two words of its subject,
  lowercase and joined by underscores — `smith_2021_fxr_bile`.
- `_v<N>`: `_v1`, then a correction as `_v2` that supersedes it. A run supersedes only artifacts
  it published itself.

Every table is CSV text in its property, reached through a Content named `<property>_csv`.

How each artifact is sized when published is [size_classes.json](size_classes.json), under the
rules of Symposium's `reference/SIZING.md`. What a Ground cites — the claim set, the pointers, the
verdict — always stays embedded; one over the size the community's embedding policy asks review
at is refused, to be narrowed to what the judgments rely on. The appraised items and the proposed
tests are tables: either one over its limit is moved by `publishing publish` into a file, reached
through `<property>_download` in place of `<property>_csv`; the report's text over its limit is moved the
same way into `text_download`, and its `text` becomes its summary, the file written beside the
report's artifact file, `<artifact name>.summary.md` beside `<artifact name>.json`; the summary
is never a property, and nothing else of an artifact changes when it is published. A reader
takes a table or the report's text in either form.

## The artifacts

| Artifact | Type | Member, role | Topic | Always there |
|---|---|---|---|---|
| Goal | `ResearchGoal` | Lead, `principal` | `goal` | `text`, the hypothesis word for word and nothing else; `description`, the scope, the corpus goals as the evidence base and what a complete result is; `skill: symposium-evaluate-hypothesis`, `mode: hyp_eval`, `short_name` (the goal short name), `corpus_sources` (each `{community, goal, skill}`), and `prior_evaluation` (`{community, goal}`) where the run builds on one |
| Claim set and criteria | `ClaimSet` ([below](#the-claimset-type)) | Methodologist, `hypothesize` | `claim_set` | the tables `claims` and `rivals`; `verdict_scale`, `certainty_scale` and `integration_rule`, word for word |
| Pointer | the corpus artifact's type | Librarian, `importer` | `pointer_<key>` | as [Pointers](#pointers) sets out |
| Appraisal | `Analysis` | Analyst, `researcher` | `analysis_appraisal` | `procedure`: the appraisal domains, tier, contrast, severity and independence, as phase 6 of HYP-EVAL.md states them; `inputs`: the pointers |
| Appraised items | `Data`, `produced_by` the appraisal | Analyst, `researcher` | `data_appraisal` | the table `items` |
| Claim Argument | `Argument` | Analyst, `researcher` | `claim_<id>` | `claim_id`, `claim_verdict`, `certainty`, `genre: finding`; its Grounds cite pointers; its rationale links the appraised items, `@<data_appraisal>`, naming the item ids it weighs |
| Challenge | `Argument`, as the critic's charter and the discourse policy set out | Skeptic, `critic` | `challenge_<id>` | `claim_id`, `claim_verdict`, `certainty`, `stance` |
| Defect report | `Message` | Skeptic, `critic` | `defect_<id>` | — |
| The Adjudicator's own reading | `Argument` | Adjudicator, `researcher` | `adjudication_<id>` | as for a claim Argument |
| Verdict | `Argument` | Adjudicator, `researcher` | `verdict` | `outcome`, `certainty`, `relation_decided`, `mechanism_decided`, `basis`, `claims_tested`, `claims_total`; the table `decisions`; its Grounds cite each adopted Argument's primary Assertion |
| Proposed tests | `NonGroundable` | Methodologist, `hypothesize` | `proposed_tests` | the tables `gaps`, `tests` and `abstentions`; `recommendation` |
| Report | `NonGroundable`, as [EVAL-REPORT.md](EVAL-REPORT.md) sets out | Adjudicator, `scout` | `report` | its summary file beside its artifact file, as [EVAL-REPORT.md](EVAL-REPORT.md) sets out |

A criteria correction is a superseding `ClaimSet`, `claim_set_v2`, naming in its
`supersedes_rationale` the claim, the rating as fixed, the corrected rating, and the item that
showed it. It differs from the version it supersedes only in the `diagnosticity` of the claims its
rationale names, each lowered.

## The tables

**`claims`**, in the claim set, one row per claim:

| Column | Holds |
|---|---|
| `claim_id` | `C1`, `C2` … ; `C1` is the relationship claim |
| `type` | `relationship`, `context`, `mechanism`, `reversal`, `premise` |
| `importance` | as in [The values](#the-values) |
| `diagnosticity` | as in [The values](#the-values), for a mechanism step or a reversal; empty otherwise |
| `rival` | the `rival_id` it separates from, for a mechanism step or a reversal; empty otherwise |
| `builds_on` | the `claim_id` it builds on, or empty |
| `statement` | the claim |
| `scope` | its population, context and conditions |
| `expected_if_true` | what should be observed if it is true |
| `counts_against` | what would count against it |

**`rivals`**, in the claim set, one row per rival:

| Column | Holds |
|---|---|
| `rival_id` | `R1`, `R2` … |
| `statement` | the rival explanation |
| `separating_observation` | the observation on which it and the hypothesis disagree, or `none` |

**`items`**, in the appraised items, one row per item:

| Column | Holds |
|---|---|
| `item_id` | `I1`, `I2` … |
| `claim_id` | the claim it bears on |
| `pointer` | the pointer it reads from, by address, as a link: `[<key>](@<name>)` |
| `direction` | as in [The values](#the-values) |
| `evidence_kind` | `experimental`, `observational`, `mechanistic`, `review` |
| `tier` | as in [The values](#the-values) |
| `contrast` | whether it compares with and without the cause, and whether the effect could be seen |
| `severity` | whether it would have come out differently were the claim false, and why |
| `independence_group` | its group: items sharing a laboratory, a cohort or a dataset share one |
| `retraction_status` | as the corpus artifact states it: `none`, `retracted`, `corrected`, `expression_of_concern` |
| `reason` | the reason for its ratings |

**`decisions`**, in the verdict, one row per claim:

| Column | Holds |
|---|---|
| `claim_id` | the claim |
| `importance` | as in the claim set |
| `final_verdict` | as in [The values](#the-values) |
| `final_certainty` | as in [The values](#the-values) |
| `adopted` | the Argument adopted, by its own address, as a link: `[<claim>](@<name>)`, naming the Argument and none of its Objects; the verdict's Grounds are what cite its primary Assertion |
| `skeptic_agreed_unseen` | `true` or `false` |
| `tier_basis` | `establishing`, `supporting_only`, or `none` where the claim is not tested: the tier of the evidence the final verdict rests on |

**`gaps`**, **`tests`** and **`abstentions`**, in the proposed tests:

| Table | Columns |
|---|---|
| `gaps` | `claim_id`, `gap` |
| `tests` | `rank`, `claim_id`, `rival`, `system`, `intervention`, `readout`, `if_true`, `if_false`, `rules_out` |
| `abstentions` | `claim_id`, `reason` |

## The values

| Property or column | Values |
|---|---|
| `claim_verdict`, `final_verdict` | `supported`, `partially_supported`, `contradicted`, `mixed`, `not_tested` |
| `certainty`, `final_certainty` | `high`, `moderate`, `low`, `very_low` |
| `importance` | `must_hold`, `should_hold`, `nice_to_hold` |
| `diagnosticity` | `high`, `moderate`, `low` |
| `tier` | `establishing`, `supporting_only` |
| `direction` | `for`, `against`, `neutral` |
| `stance` | `contests`, `qualifies` |
| `outcome` | `refuted`, `weakened`, `stands` |
| `basis` | `evidence_for`, `no_establishing_against`, `establishing_evidence_against` |
| `relation_decided`, `mechanism_decided` | `true` or `false`, as JSON booleans, unquoted |
| `claims_tested`, `claims_total` | whole numbers; `claims_tested` counts the claims whose final verdict is not `not_tested` |
| `gap` | `not_tested`, `partial_coverage`, `must_hold_contradicted`, `proxy_only`, `rival_not_separated`, `supporting_only`, `low_diagnosticity`, `premise_unverified`, `conflicting_evidence`, `corpus_gap` |
| `recommendation` | `accept`, `reject`, `pursue`, `pursue_to_discriminate`, `deprioritize`, `abstain` |

`verdict_scale`, `certainty_scale` and `integration_rule` hold, word for word, the scales and the
rule with its floor that phase 3 of HYP-EVAL.md fixes.

## The `ClaimSet` type

A type of this skill's own: the evaluation's preregistered protocol — its claims, its rivals and
its criteria — from which the verdict is computed by rule. It is never evidence. Its header
declares `groundable: false`, and its `claims_csv` and `rivals_csv` Contents are addressable, so a
claim Argument links its claim's row in prose without grounding on it.

The Methodologist publishes it under `hypothesize`, which the run allows by registering `ClaimSet`
for that role at `publishing start`, with `--role-types`: `{"hypothesize": ["ClaimSet"]}`. The gate
accepts it with Symposium's REVIEW finding for a type its profile does not define, and the report's
*Method and departures* names that finding.

## Pointers

A Ground cites an address in its own record, and the corpus is another record. The bridge is a
**pointer**: an artifact in the eval community that stands for one corpus source and carries what
the corpus embeds of it. The Librarian makes one for each corpus source a judgment relies on, as
the same type the corpus gave it. It carries:

- **the content, reproduced exactly** — the quoted text or the data values the corpus artifact
  embeds, character for character, as content a Ground may cite. Where that content is larger than
  the size at which the community's embedding policy asks for review, it carries the passages and
  the rows the judgments rely on, each exactly as the corpus has it: a passage whole and
  contiguous, a verbatim span of the corpus text, with passages apart by a blank line; a table's
  header and whole rows. Nothing is dropped from inside a passage, so a qualifier stays with what it
  qualifies;
- **a `download` Content**, marked as one a Ground may not cite, whose `location` is the corpus
  artifact's data-server location, `<server>/v1/communities/<community>/artifacts/<artifact
  name>`, and whose `access_method` says how a reader with access to that community fetches it.
  This is the pointer's provenance;
- **`corpus_community`, `corpus_goal` and `corpus_artifact`**: the corpus community, the corpus
  goal whose graph holds the artifact, and the artifact's name, so every fact the evaluation draws
  stays with the goal it came from. A pointer to an artifact of the earlier evaluation
  (`prior_evaluation`) in another community names that evaluation's community and goal here;
- **`authors`, and the publication's own `identifier`**, so a reader holding no access to the
  corpus can still tell which work it is;
- **`retraction_status`**, as the corpus artifact states it;
- **an `import_method`** saying that the content is reproduced from an artifact in the corpus
  community, which artifact, and whether whole or in part; in part, what was left out.

**Copy by script, and compare.** A short script reads the content out of the corpus artifact's
file in the corpus copy and writes it into the pointer. Then compare the two, byte for byte, before
submitting. A passage retyped is a passage in which a dash, a space or a Greek letter can change,
and a pointer one character off is a different text under the corpus's name.

**Grounds cite the reproduced content**, by the exact words or the exact cells. The gate then
checks every quotation against the pointer, and a reader who follows one arrives at the corpus's
own words.

**Write the corpus's artifact names as literals.** Text carried over from the corpus may name
other artifacts of that record, and may link to them. Here those names resolve to nothing, and a
link to one is a citation the gate refuses. Put each such name in a code span, and say once in the
`import_method` that names written that way belong to the corpus community.

**Where a pointer carries part of a source and a later judgment needs more**, the Librarian
publishes a superseding pointer with the further passage, and the judgment cites that one.

**What stays on trust** is whether the curator's rendering matches the original article. No record
can check that. The report says so under *Certainty and limits*.
