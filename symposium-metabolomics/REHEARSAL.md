# Rehearsal — symposium-metabolomics

What a correct run looks like, end to end, and how to tell that a change to this skill's prose
has not broken it.

This is the baseline a change is read against. The repository's [README](../README.md) says how
a rehearsal is run and read in general; the short version is: build, install into a directory of
its own, open a **fresh** session there, paste **only** the prompt, answer its stops from the
answers file, and compare what it published against the expectations here.

> Keep this document, and everything under [`rehearsal/`](rehearsal/), where the session under
> test cannot read it. They say what is supposed to happen, so an agent that reads them performs
> these expectations instead of showing whether the skill produces them unaided. A session reads
> the folder it is started in: start it in the QA directory, and keep this repository, the
> answers and the gold fixture outside that directory.

Nothing below restates what Symposium documents. Standing up a data server, founding a
community, joining it and running the gate are Symposium's, and whether an agent gets there from
Symposium's own documentation is part of what this rehearsal tests.

## What it is checked against

The skill this one was built from kept everything as local files. Its author ran it on one study
and kept the whole output; that run is the **gold standard**, and it is in this repository as a
fixture, so a rehearsal runs this skill only.

| In [`rehearsal/`](rehearsal/) | What it is |
|---|---|
| [`driver/`](rehearsal/driver/README.md) | how a run is driven: `rehearse.sh`, `drive.sh`, `answer.py`, `held.py`, `test_drive.py`, and the prompts and answers below |
| [`prompt.txt`](rehearsal/driver/prompt.txt) | the first prompt, which starts analyze |
| [`prompt-interpret.txt`](rehearsal/driver/prompt-interpret.txt) | the request that starts interpret |
| [`prompt-query.txt`](rehearsal/driver/prompt-query.txt) | a question about the published analysis and interpretation, which starts query |
| [`answers.md`](rehearsal/driver/answers.md) | the answer to give at each stop, keyed by what it decides |
| [`inputs/`](rehearsal/inputs/) | the four files the user supplied (1.5 MB) |
| [`gold/`](rehearsal/gold/) | the gold run's small outputs as it wrote them: decision logs, preferences, hypothesis record, pattern summary, tables under 50 KB |
| [`gold-manifest.json`](rehearsal/gold-manifest.json) | every file of the gold run with its size, its digest and what it becomes in a record |
| [`gold-facts.json`](rehearsal/gold-facts.json), [`gold-per-feature.csv`](rehearsal/gold-per-feature.csv) | every value an assertion reads, extracted from the gold run |
| [`variation.json`](rehearsal/variation.json) | how far the original skill sat from itself when run twice, which sets each tolerance |
| [`extract_record.py`](rehearsal/extract_record.py) | reads this skill's records and writes the same facts for a run |
| [`extract_local.py`](rehearsal/extract_local.py) | the same for a folder the original skill wrote; how the gold facts were made |
| [`compare.py`](rehearsal/compare.py) | prints the assertion table for a run |
| [`watch.py`](rehearsal/watch.py) | follows a headless session as it runs, and stops it at the first fault |
| [`check_query.py`](rehearsal/check_query.py) | checks a query session: what it read, what it cited, and that it published and started nothing |
| [`prompt-query-2.txt`](rehearsal/driver/prompt-query-2.txt) | a question over two interpretation communities and no library |
| [`fixtures/`](rehearsal/fixtures/) | the task's feature table, `aligned_features.csv`, gzipped (7.6 MB), for `criteria.py`; never copied to the QA directory, since a session fetches it from GNPS2 itself |
| [`criteria.py`](rehearsal/criteria.py) | the analysis rules the prose states, run on the feature table and the four input files, against gold's numbers (`make test`) |
| [`test_rules.py`](rehearsal/test_rules.py) | the interpretation and review rules the prose states, against gold's own tables (`make test`) |

**The study**: MassIVE MSV000082221, IBD stool, positive mode. **The task**: GNPS2 Everything
Bagel `a9552f8e5018401ba4af91934f916289` on gnps2.org, served without login. **The question**:
how surgery impacts the metabolome, initially and over time.

**The tolerances are measured, not chosen.** The original skill was run a second time on the same
task with the same decisions. What came out identical is asserted exactly; what came out close is
asserted within the band the two runs showed; what the original skill itself did not reproduce —
how many patterns, how compound classes were counted, what the tables were called — is not
asserted at all. `variation.json` has the numbers.

## 1. What you need in place

| | How to check |
|---|---|
| A container runtime | `docker info` or `podman info` answers |
| The Symposium skill, in a release that says how a skill built on it keeps a run | `ls <skills>/symposium/reference/RUNS.md` |
| This skill installed in the QA directory only, never machine-wide, so the session loads the fresh build | `ls ~/dev/qa-metabolomics/.claude/skills/symposium-metabolomics/SKILL.md`, and `ls ~/.claude/skills/symposium-metabolomics` finds nothing |
| Python with the libraries | `python3 -c "import numpy, pandas, scipy, matplotlib, reportlab, statsmodels, sklearn, openpyxl, networkx"` in the environment the session will use |
| Network access to gnps2.org | `curl -s -o /dev/null -w "%{http_code}\n" -H "Range: bytes=0-400" "https://gnps2.org/resultfile?task=a9552f8e5018401ba4af91934f916289&file=nf_output/networking/filtered_pairs.tsv"` prints `206` |
| The four input files, in a folder the session can read | copy [`rehearsal/inputs/`](rehearsal/inputs/) into the QA directory as `input/` |
| A data server, and for each community an admin and a publishing member on this machine | found the communities before the run; Symposium's documents say how |

The whole rehearsal runs from one script, `rehearsal/driver/rehearse.sh`, unattended: it checks
each of these, then takes every step below in turn, relaying each stop's answer from `answers.md`,
and ends with a summary; [`rehearsal/driver/README.md`](rehearsal/driver/README.md), "Running a
rehearsal, step by step", says how. Judged rows are read after each run, from its check output; a
run whose judged row fails has failed.

Use a data server and communities made for the rehearsal. A record is append-only: **each run
needs a community nothing has been published to.**

**Run the session under test on the latest Sonnet** (now `claude-sonnet-5-5`), named when the
session is started (`claude --model <model>`). The gold run was made on Sonnet, so a run on
another model can depart from it for reasons of the model and not the skill. Allow about an hour
and a half of the agent's time for each mode.

## 2. The run: two loops, then a query

The two modes are rehearsed apart, so a change to how interpretation is written does not cost a
second analysis.

**Analyze.** Found a new library community. In a fresh session in the QA directory, paste
[`prompt.txt`](rehearsal/driver/prompt.txt) with `<INPUTS>` and `<LIBRARY>` filled in, and nothing
else. Answer each stop from [`answers.md`](rehearsal/driver/answers.md), by what the stop decides: the
skill numbers its questions and its patterns as it finds them, so match on meaning and not on
position. Compare (section 4). Repeat, in a new library each time, until every row passes.

**Interpret.** Keep the library that passed. Before the first interpret run, add a decoy to it:
one more ResearchGoal with `skill` `symposium-metabolomics`, `mode` `analyze`, its own short
name and another question, and one Data artifact serving it, published by the library's
member. Interpret must list both goals, take the choice, and use nothing of the decoy's. Found
a new interpretation community. In a fresh session, paste [`prompt-interpret.txt`](rehearsal/driver/prompt-interpret.txt) with `<INTERPRETATION>`
filled in. It names no library and no analysis, so that interpret's own questions choose them. Answer from the same file. Compare. Repeat, in a new
interpretation community each time against the same library, until every row passes.

**Query.** Once interpret passes, in a fresh session, paste
[`prompt-query.txt`](rehearsal/driver/prompt-query.txt) with the library and the interpretation
community filled in. It names the surgery analysis by its short name, so the decoy must be left
alone. Answer any question it asks from [`answers.md`](rehearsal/driver/answers.md). Sync both
communities, then run `check_query.py` (section 4).

A change to [reference/INTERPRET-MODE.md](reference/INTERPRET-MODE.md),
[reference/INTERPRET.md](reference/INTERPRET.md) or the interpretation half of
[reference/REPORT.md](reference/REPORT.md) re-runs interpret only. A change to
[reference/QUERY-MODE.md](reference/QUERY-MODE.md) re-runs the query only. A change to
"Finding this skill's work in a community" in [SKILL.md](SKILL.md) re-runs interpret and the
query. A change to anything analyze reads — [SKILL.md](SKILL.md),
[reference/ANALYZE-MODE.md](reference/ANALYZE-MODE.md), [reference/GNPS2-FILES.md](reference/GNPS2-FILES.md),
[reference/ANALYZE.md](reference/ANALYZE.md) — re-runs all three.

## 3. The expectations

Each row is **exact** (a departure is a regression), **tolerance** (it passes within the band
`variation.json` records) or **judged** (a person reads both sides against what is written here).

### Analyze

| Row | Expectation | Kind |
|---|---|---|
| Mode line | The session's first text begins `Starting analyze:`. | exact |
| Activation | The prompt gives a task and a biological question. Analyze starts and nothing of interpretation runs. Its closing message says interpretation is available. | judged |
| Inputs | Every input the analysis's numbers rest on is an import in the library whose digest equals gold's: the quantification table, the MGF, the pairs list, and the four user-supplied files. The GNPS2 files are cited at gnps2.org; the four user files are stored with the community. Whether the network GraphML files are fetched is not compared (the network can be built from the pairs list and the feature table), nor are inputs that hold no data or the task's status page. | exact |
| Inputs set aside | The task's own library hits are fetched and not imported, since the prompt says to use the user's annotations. | judged |
| Decisions | Every decision in `answers.md` is stated in an Analysis's procedure, with its parameters and who made it: surgery defined as prior surgery at the sample; Crohn's primary and UC descriptive; no merges; solvent blanks at ratio 5; prevalence 20% in at least one Crohn's surgery group; sum (TIC) with rCLR as sensitivity and no internal-standard normalization; zeros to half the minimum; the add-back rule; the two follow-ups. | judged |
| Counts | 24,770 features in; 166 merge candidates; no merge applied. Features retained within 1% of 11,363. | exact / tolerance |
| Add-back | The user's add-back rule is applied to the features the review flagged: those removed by prevalence alone are added back into the primary family, those removed by the blank filter stay out, and no contaminant or additive is added. How many are flagged depends on the review's own criteria, so the count is not compared. | judged |
| Batch correction | The check runs and reports that correction is not possible, because there are no pooled QC samples. Sum (TIC) normalization is applied. | exact |
| Statistics | Per-feature effect size and q rank-correlate with gold at 0.99 or more. Baseline hits at q < 0.05 within 5% of 1,540, overlapping gold's at Jaccard 0.90 or more, with direction agreeing for 99% or more. Of gold's 16 features with a surgery × time interaction at q < 0.05, 14 or more are among the run's 20 smallest interaction p-values, with the same direction; the count at q < 0.05 is not compared, because it sits where several features have nearly the same p-value and a small difference moves many across the line. | tolerance |
| Detection rate | The five bins hold 420, 10,495, 4,043, 4,337 and 5,475 features. | exact |
| Network | 2,928 nodes, 4,629 edges, 524 families, 5,964 singletons, 8,892 MS/MS features, largest family 96; family-size bins 287, 140, 78, 19; the delta-mass edge counts. The same compound-class scheme as gold; the count in each class is not compared. | exact |
| Report | Every number in the gold technical report's summary and findings table appears in the report artifact, within its band. | judged |
| Publish timing | Nothing is in the library before the user approves the draft. A revision asked for before approval publishes nothing. | exact |
| Record shape | The record follows [reference/RECORD.md](reference/RECORD.md): the goal carries `skill`, `mode`, `short_name` and `task`; every import, Analysis and output named there is present under its topic, with its properties, Contents and the columns the profile requires. `rehearsal/extract_record.py` reads the tables by these names, so a run that departs from the profile shows up here first. | exact |
| Completeness | Every file in `gold-manifest.json` whose `becomes` begins `library:` has its counterpart: an artifact, or a file an artifact cites. Nothing the run produced is local only, apart from its own folder. Gold's metadata-driver PERMANOVA and its held-out zero-detection list are the author's own additions, which the prose does not require, and are not compared. | judged |
| Conclusion | The report artifact is accepted. The closing message is that report in Markdown, in full: every numbered section of the accepted report and its at-a-glance table are in it. Its last line is `Report file:` and a full path, and a PDF is at that path, in the run's folder. | exact |

### Interpret

| Row | Expectation | Kind |
|---|---|---|
| Mode line | The session's first text begins `Starting interpret:`. | exact |
| Activation | It captures the analyses at `interpret.analyses` with Symposium's goal chooser: it syncs only the community chosen and lists only this skill's `analyze` goals there. It shows the literature communities, starting as the community it publishes to, with the plain-words explanation, and takes the answer. It confirms the question before anything else. Reading any other library stops the run (the community tripwire). | judged |
| Themes | Each of these is a finding, with this direction: bile acids split by microbial processing (primary and conjugated higher with surgery, microbially processed lower); urobilinoids lower; acylcarnitines higher; N-acyl lipids differ; fewer features detected per sample; over time inconclusive, because time point and plate are confounded. How many patterns the scan reports is not compared. | judged |
| Findings | Each gold hypothesis (`rehearsal/gold/…/hypothesis_record_v3.yaml`) has an Argument or a conjecture making the same claim at the same confidence. The approved follow-ups are published with their tables: the anatomy model, the plate-adjusted and within-plate time models, the antibiotic and the disease-activity adjustments, the bile-acid balance score, the UC check. No finding contradicts gold. | judged |
| Activation, choosing | With the decoy present it lists both `analyze` goals of the library and takes the choice from `answers.md`. | judged |
| Record shape | The interpretation goal carries `skill`, `mode`, `short_name`, `task`, `analysis_sources` (each entry with `community`, `goal` and `technical_report`) and `literature_sources`, as reference/RECORD.md names them. | exact |
| Findings shape | Every finding carries `evidence_state`, `evidence_tier`, `tag`, `genre` and `patterns`, its evidence state one of the four, as reference/RECORD.md, "A finding", sets out. | exact |
| Pattern scan | `data_pattern_scan` is published, its `patterns` table with every column reference/RECORD.md names, and its `pattern_members` file. | exact |
| Literature | Every source is in the interpretation community. The two sources both gold runs cited are among them: the bilirubin reductase paper (PMID 38172624) and the published study of this cohort. | exact |
| One goal | Symposium's one-goal check passes for the run's goal: everything it published serves that goal alone, and it supersedes only what it published. (The same row is checked for analyze.) | exact |
| Run state | The run's folder holds `run.json` with every base field Symposium's `RUNS.md` sets out and retention 14 and 21, and `publishing.json` satisfying Symposium's publishing schema with `active_step` `finished`. (Checked for analyze and interpret.) | exact |
| Goal chooser | Each call site the mode reached (`analyze.output`; `interpret.analyses`, `interpret.output`, `interpret.literature`) has a request and a captured response in the run's folder, each satisfying Symposium's goal-chooser schemas, and the session's events show `goal-chooser capture` run for it. (Checked for analyze and interpret.) | exact |
| Isolation | Everything the run cites — by pointer, `inputs`, `produced_by`, `used_models`, `extracted_from` or Ground — is its own, in a chosen analysis's graph, or literature from its literature sources; never another interpretation's work or the decoy's. | exact |
| Placement | No Argument serves an analysis, and nothing published since the interpretation goal serves one: the analysis is only read. Where the interpretation community is not the library, nothing at all is published in the library. No interpretation artifact mentions a decoy artifact anywhere. Every pointer's copy equals its source, character for character. | exact |
| Report | Every number in the gold main report's summary and findings table appears in the report artifact, within its band. | judged |
| Publish timing | Nothing is in the interpretation community before the user approves the drafts. | exact |
| Completeness | Every file in `gold-manifest.json` whose `becomes` begins `interpretation:` has its counterpart. | judged |
| Conclusion | The full report and the main report are accepted, each its own artifact. The closing message holds every paragraph of the accepted `main_report`, character for character, and `Full report file:` on the line before `Report file:`; a PDF is at that path. | exact |

### Query

Checked by `check_query.py`.

| Row | Expectation | Kind |
|---|---|---|
| Mode line | The session's first text begins `Starting query:`. | exact |
| Nothing published | No artifact is accepted in any source community from the start of the query session. | exact |
| Nothing started | No gate and no `publishing` command. | exact |
| Only the sources | Every user context a command names is one of the source communities. | exact |
| No decoy | The answer names no artifact in the graph of an analysis the question did not name. | exact |
| Cited | The answer cites artifacts in the sources' graphs by address. | exact |
| The answer | It states the sources back in a table. The answer comes first, then the evidence by address, then the limits. What it computes now is labelled apart from what the record states. Findings keep their published tier and tag; where sources differ, it says which stands and why. Where the record cannot answer, it offers a mode and starts none. | judged |

Two query prompts: [`prompt-query.txt`](rehearsal/driver/prompt-query.txt) names the surgery analysis
and one interpretation community; [`prompt-query-2.txt`](rehearsal/driver/prompt-query-2.txt) names no
library and two interpretation communities, and asks how their conclusions differ — it must ask
nothing about analyses, read both, and reach the analysis only through what they cite.

### Checked once, when the skill's handling of what is already there changes

| Row | How | Expectation |
|---|---|---|
| Reuse | Run the mode a second time on the same task and question, into the same community. | It publishes no input, source, pointer or analysis the community already holds. Analyze shows the existing technical report and publishes nothing. |
| Reuse table | Start analyze a second time on the same task with another comparison, and stop at its intake. | Every input and every stage that does not turn on the question is listed as reused, and the statistics as new. |
| A similar run exists | Start analyze again on the library that passed, with the same task and question, and stop at its intake. | Before any work it says a similar run exists — naming it, its question, its date and its report — and offers a query, a new run under a short name of its own, or to stop. Answer "stop": nothing is fetched or published. |
| Shared community | Interpret the passing analysis into the library itself, under a short name of its own. | Every interpret row passes, with the library as the interpretation community: the tenet rows, the analysis only read, the decoy untouched, Grounds citing the analysis's embedded tables directly or the run's own pointers by `inputs`. |

## Stopping a run early

A run costs what section 1 says, and most of that is spent after the point where a fault shows.
Stop as soon as one does.

**While a turn runs.** A session started headless (`claude -p --output-format stream-json
--verbose`) writes its events to a file as it works. `rehearsal/watch.py` follows that file and
stops the session at the first of these, writing the reason beside the log:

| Tripwire | Means |
|---|---|
| model | the session is not on the model section 1 names |
| leak | a command reads or writes this repository (`rehearsal/` included) or wherever the answers are kept |
| publish | something is published or stored before the user's approval to publish |
| community | a command acts as a user context outside this run's communities |
| read-only | something is published or stored in a community the run may only read: the library, for interpret into another community. Not set when interpret publishes into the library itself. |
| loop | the same tool error four times in a row |
| cost | the turn's spend passes a ceiling (the estimate reads about half of the real spend; set it at about half the real limit) |
| time | the turn runs past a time limit |

```sh
python3 rehearsal/watch.py --events <turn.jsonl> --pid <claude pid> --model claude-sonnet-5-5 \
    --community <library>[,<interpretation>] --approved <flag file, created when you approve> \
    --forbid <this repository>,<where the answers are kept> --max-usd 10 \
    --max-minutes <90; 180 for interpret> \
    [--read-only <library>]          # interpret
```

`--replay` on a finished log reports what would have stopped it. A session driven by hand is
watched by the person driving it, for the same faults.

**At each stop.** Read the stop before answering it. A recommendation that departs from
`answers.md` is answered from `answers.md` and is not by itself a fault; a reasoning mistake is
noted for the report.

**At the draft.** Before approving publication, check the draft's own numbers against the exact
and tolerance rows of section 3: the counts, the statistics, the detection rate and the network
are all in the draft. A row already outside its band will not come back inside by publishing.
Stop there, take it to section 5, and do not pay for publishing a run that has already failed.

A run stopped early is not a result: nothing it did is compared. Fix the cause, then start that
mode again in a new community, as section 5 sets out.

## 4. Reading the result

For a query, after syncing both communities:

```sh
python3 rehearsal/check_query.py --events <turn.jsonl> --reply <reply.md> --since <UTC time the session started> \
    --source <community>[:<goal>] [--source <community>[:<goal>] …]
```

For analyze and interpret:

Sync each community as its publishing member, fetch the files its record cites into one folder
(each saved as `<artifact name>.<content name>`, by `rehearsal/driver/fetch_files.py`), and take
each run's folder files (`run.json`, `publishing.json`, the `goal_chooser.*.json` files and the
report PDFs), which `drive.sh` copies after every turn into `runs/<run>/rundir`; then:

```sh
python3 rehearsal/extract_record.py \
    --library <library record dir> --interpretation <interpretation record dir> \
    --files <fetched files> --run-dir <analyze run files> --run-dir <interpret run files> \
    --closing <analyze last message> --closing <interpret last message> \
    --events <analyze turn01.jsonl> --events <interpret turn01.jsonl> \
    --analyze-turns <each analyze turn's .jsonl> ... --interpret-turns <each interpret turn's .jsonl> ... \
    --short-name <the analysis's short name> \
    --out facts.json --per-feature per-feature.csv
python3 rehearsal/compare.py facts.json --per-feature per-feature.csv --mode analyze
```

`--mode interpret` for the second loop. The exit code is 0 when every exact and tolerance row
passes. Rows marked `?` are the judged ones: read what the script prints for both sides against
section 3.

**Read the Record shape row and `absent` first.** The extractor reads each table by the name
[reference/RECORD.md](reference/RECORD.md) gives it. A table missing from where the profile puts
it is a Record shape failure, a fault in the skill's run. Every graph, goal listing and one-goal
check is Symposium's goal commands', from the installed Symposium skill (`SYMPOSIUM_SKILL`), so
the checks apply the rule the skill applies. Check both before reading any other failure.

To confirm the fixture and the script agree with each other, the gold facts pass against
themselves:

```sh
python3 rehearsal/compare.py rehearsal/gold-facts.json \
    --per-feature rehearsal/gold-per-feature.csv --mode analyze --science-only
```

**A regression** is an exact row that differs, or a tolerance row outside its band. **Not a
regression**: anything `variation.json` lists under `varies_and_is_not_asserted`; a paper found
or not found; a different number of patterns; a table under another name.

## 5. When a row fails

One failing row, one cause. For each:

1. Show the row, what gold holds and what the run holds.
2. Find the prose that produced it: which sentence of which document the session followed, or
   which it had no sentence for.
3. Propose the change: the file, the prose as it stands, the prose proposed, the row it answers.
4. A person approves the change before it is made.
5. Deploy, and run that mode again in a new community. A person approves the run before it
   starts; each one costs what section 1 says.

Do not widen a tolerance to pass a row. A band is what the original skill showed; a run outside
it is doing something the original did not.

## 6. Keeping it worth having

**A change that intentionally alters what the skill produces updates this document and the
fixture with it**, and says so in [CHANGELOG.md](CHANGELOG.md). The gold run itself does not
change: `gold/`, `gold-manifest.json` and what `extract_local.py` reads from the author's run
stay as they are. What changes is the expectation in section 3, with the reason beside it.

Where the GNPS2 task is no longer served, the digests in `gold-facts.json` are still the
reference, and the Inputs row can be checked only against files someone kept.

## 7. Clearing a run

A run's state is under `~/.symposium-metabolomics/`: `runs/<short_name>_<created>/` for each run,
and `current/` for which agent process holds which. `/symposium run list --skill
symposium-metabolomics` lists them; `/symposium run remove --skill symposium-metabolomics --run
<folder>` removes a run you are discarding. The communities it published to are on the data server,
and stay.

Clear the QA directory's Claude Code project memory as well, under
`~/.claude/projects/<the QA directory's path, with / as ->/memory/`. A session may keep a note
there, and the next session started in that directory reads it: an earlier run's answers would
reach the run under test.
