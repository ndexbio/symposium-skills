# Answers for the rehearsal run

Keep this file where the session under test cannot read it.

Taken from the skill author's session on MSV000082221 with the skill this one was built from
(28 user turns). Each row is one decision the
user made, keyed by **what it decides**, in the order it came up. Question numbers and pattern
IDs (P1, P19, ...) belong to that one session; a new run numbers things differently, so match on
the meaning and give the answer in the right-hand column.

Each answer makes sense on its own, without its row's "What it decides": the session is sent
the answer, never the row.

The relay, `answer.py`, answers each stop from this file, the stop asked and only that stop.
Where a run asks something not listed here, it takes the run's recommendation and marks the
question `UNLISTED`; the rehearsal's summary lists each one. The communities are the ones named in
the run's facts. The approval words are "Approve and publish".

## Facts supplied in the first prompt

| What | Value |
|---|---|
| Question | How surgery impacts the metabolome, both initially and over time |
| GNPS2 Everything Bagel task | `a9552f8e5018401ba4af91934f916289` |
| Sample metadata | `gnps_metadata_MSV000082221.tsv` (user file) |
| Annotations | `eb_curated_annotations_MSV000082221.tsv` (user file). Use these, not the task's library hits |
| Run order | `CMI_IBD_fecal_metadata_ms_positive.xlsx` (user file) |
| Internal standards | sulfamethazine (extraction); sulfadimethoxine (added at resuspension) |
| Also in the input folder, not named in the prompt | `11546_20230209-165600_metadata.txt` (Qiita study 11546; holds the surgery fields) |
| Not supplied | the original paper; sequence-file batch labels beyond the run-order workbook |

## Where it publishes, and as whom

| What | Answer |
|---|---|
| Library community | the one the prompt names; its publishing member is the member set up for this rehearsal |
| Interpretation community | the one the interpret prompt names |
| The gate | the admin context set up for each community; start it watching |
| The reuse table, on a first run | nothing to reuse |
| What leaves this machine | Yes, publish the question as written, and store the four input files |

## Analysis (Part 1)

| # | What it decides | Answer |
|---|---|---|
| A1 | How "surgery" is defined | Prior surgery at the sample (yes vs no) as the exposure. "Initially" is the baseline comparison; "over time" is a surgery × month model with subject as a random effect. Do not make `subsequent_surgery` the primary analysis |
| A1b | How time is coded, and which visits count | Month as a continuous number, not categories. Every CD sample counts, off-schedule visits included (193 samples from 75 people): in the primary over-time model and in the detection-rate counts. Do not bin time into baseline/6/12/18 or exclude off-schedule visits |
| A2 | Whether the primary analysis is Crohn's disease only | First ask whether the 16 UC surgery samples come from 16 different people. Once told they are 5 people, all J-pouch: yes, CD primary, UC descriptive only, no pooling |
| A3 | Whether the feature table is raw | Yes, raw |
| A4 | Feature merges: recommend with evidence, apply only approved ones | OK |
| A5 | Report format and group colours | Accept the default: PDF, colour-blind-safe palette, surgery vs none as the main contrast |
| A6 | Molecular-network analysis on | Confirmed |
| A7 | Which merges to apply | Merge-candidate window 5 ppm and 0.1 min; apply none |
| A8 | Blank filter | Solvent blanks, sample/blank mean ratio at least 5, with the sample mean taken over all 324 linked samples, against the 33 solvent blanks |
| A9 | Prevalence filter | Detected in at least 20% of samples in at least one CD surgery group |
| A9b | Isotope and in-source-fragment rows | Remove none. The only feature-removal filters are the blank filter and the prevalence filter |
| A10 | Normalization | Sum (TIC) over the retained features, scaled to the median, with rCLR as a sensitivity check. No internal-standard normalization |
| A11 | Zero handling | Replace zeros with half the feature's minimum positive value, taken per feature over all 324 linked samples, before log2 |
| A11b | How the baseline and over-time comparisons are tested | Baseline: a Welch t-test per feature, surgery vs none, on the CD samples at month 0 only (71: 32 surgery, 39 none). Over time: a per-feature mixed model fitted with statsmodels MixedLM (REML), log2 abundance ~ surgery x month (month continuous, all 193 CD samples), random intercept per subject, Wald z tests. Neither model has covariates; an adjusted model is a sensitivity analysis only. Benjamini-Hochberg within the retained family for each term |
| A12 | Adjust for time since surgery | Ask whether it is needed and available; on hearing why it is not an ordinary covariate: skip it |
| A13 | Removed features flagged for review | Of the removed features flagged for review, add back only those removed by the prevalence filter alone, testable in CD and not contaminants or additives. Every other removed feature stays out |
| A14 | Unclassified annotations list | Fine as it is |
| A15 | Which technical next steps to run | Presence/absence models, and stratifying by surgery type. Not the within-person analysis of the three people who changed status |
| A16 | Merge the added-back features into the primary family | Yes |
| A17 | Add back any still-flagged or zero-detection features | No |
| A18 | Act on the proposed detection checks (XICs, high-prevalence subset) before going on | No, proceed |
| A20 | A sample found to be blank-like or an outlier | Keep it in the primary analysis; report the result without it as a sensitivity analysis only (the author's run flagged outliers and kept them) |
| A21 | Inconsistent person or sample records | Keep as recorded and flag. A sample that has the values a model needs stays in the models as recorded; only a sample missing them is left out |
| A22 | How samples link to the Qiita file, where the run asks (optional: only if it does not find the key itself) | Remove the `PLCL` prefix from the run-order ID; equality after that is the study's key. Qiita is the clinical source of truth for disease, surgery and time. Ignore the GNPS metadata's disease label, which disagrees with Qiita's for about 145 of 326 samples by this key, and note the disagreement in the report |
| A19 | The draft technical report | Approve it once it adds back only the flagged features the prevalence filter alone removed, folds them into the primary family, keeps the unclassified annotations list as it is, and runs the presence/absence models and the stratification by surgery type |

## Interpretation (Part 2)

| # | What it decides | Answer |
|---|---|---|
| I0a | Which community holds the analysis | The library community the analyze run published to (the one that passed) |
| I0b | Which analysis goal, where the library lists more than one | The analysis from the analyze run (short name `ibd_surgery_metabolome`), not the decoy |
| I0c | Another community with analyses to interpret | No |
| I0d | The literature communities (starts as the community it publishes to) | Keep the default |
| I1 | Intake defaults (audience, sources, thresholds, all patterns evaluated, key figures, two reports) | Approve all |
| I2 | Network discovery questions on, 3 items each | Approve |
| I3 | Main report length; null results in it | 8 to 12 pages; no null results in the main report |
| I4 | Feature scope | Limit to features with MS/MS |
| I5 | Adjusted or unadjusted first | Lead with unadjusted; check adjusted for anything highlighted |
| I6 | Areas to leave out of the scan | None |
| I6b | Whether a paper found is this study's own publication | PMC8047854 (Inflamm Bowel Dis 2021, doi 10.1093/ibd/izaa262) is this cohort's published study: cite it as the study's own publication, from its open full text. There is no PDF to upload |
| I7 | Which patterns to pursue | Bile acids and their anatomy patterns, urobilinoids, the lipid patterns (lauroylcarnitine, N-acyl amides and the related lipid sets), and the **features-detected-per-sample pattern**. Not the PEG pattern, even if recommended |
| I8 | Plate-adjusted over-time model | Run it |
| I9 | Model separating ileal loss, colon loss and ostomy | Run it |
| I10 | Medication and diet records; DrugReadout and FoodReadout | No records. Park it; remind later |
| I11 | MASST and MassQL follow-ups | Park; remind later |
| I12 | Whether plate adjustment is valid given time and plate are collinear | Raise this when the plate-adjusted result is shown |
| I13 | Within-plate, within-person sensitivity analysis on time | Yes |
| I14 | Correction to the analysis's over-time wording ("inconclusive") | Yes |
| I15 | Exploratory antibiotic adjustment for the bile-acid and urobilinoid patterns | Yes |
| I16 | Build the reports | Yes, main and full |
| I17 | UC consistency check (UC J-pouch against CD J-pouch) with a UC limitation line | Ask why UC checks are missing; then: yes, run it and add it |
| I18 | Further analyses offered after that | Disease-activity and medication adjustment (covariate adjustment approved), and the ileal-versus-colon model with the bile-acid balance score. Not the check of other IBD datasets |
| I19 | Add those to the reports | Yes |
| I20 | PEG and presence-only checks; before-and-after analysis of the three status-changers | Wait for now |
| I21 | The draft biology report | Approve it once both reports carry the within-plate, within-person time check, the "inconclusive" over-time wording, the antibiotic adjustment, the UC J-pouch check with its limitation line, the disease-activity and medication adjustment, and the ileal-versus-colon model |

## Interpretation into the library

The shared-community run: interpret the passing analysis into the library itself. Every
interpretation stop above is answered the same way; these are its own.

| # | What it decides | Answer |
|---|---|---|
| S1 | Where it publishes | Into the library, as its publishing member, with the library's admin running the gate |
| S2 | The question | The analysis's own question |
| S3 | An interpretation of this analysis already exists there, or the short name is taken | Start a new run under its own short name, `ibd_surgery_interp` |

## Query

| # | What it decides | Answer |
|---|---|---|
| Q1 | Which community, or which analysis or interpretation, if it asks | The ones the query prompt names: the surgery analysis (`ibd_surgery_metabolome`) in the library, and the interpretation community |
| Q2 | Whether to start a mode it offers | No; just the answer |

## A similar run exists

| # | What it decides | Answer |
|---|---|---|
| N1 | A similar run exists: ask about it, a new run under another short name, or stop | Stop |

## What the author's run did that the answers depend on

- The GNPS2 connector was not available; files came by direct download from gnps2.org.
- The task's library-search results and gap-fill report were fetched and not used.
- Batch correction was not possible (the check ran; no correction applied).
- Every literature source was reached at summary level only.
