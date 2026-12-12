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

The rehearsal supports one agent, Claude Code 2.1.288 or later: every session runs as `claude -p`, and the
watcher, the checks and the replies all read Claude Code's headless event stream, which the
rehearsal needs as it is ([driver README](rehearsal/driver/README.md#what-you-need)).

Nothing below restates what Symposium documents. Standing up a data server, founding a
community, joining it and running the gate are Symposium's, and whether an agent gets there from
Symposium's own documentation is part of what this rehearsal tests.

## When to run it, and keeping it current

**Run this rehearsal locally, and have it pass, at the end of every development cycle on this
skill, before its pull request is merged to `main`**: after `make lint` and `make test` pass, run
`symposium-metabolomics/rehearsal/driver/rehearse.sh` on the change as it will be merged, and put its verdict
line in the pull request. It is the only test that runs the skill live, with an LLM, against a
data server, so it is the only one that shows the change works and nothing regressed; CI cannot
run it. **A change that alters what the skill does updates this document, the answers file and
the checks in the same pull request**: a rehearsal behind the skill fails for reasons nobody can
tell apart from defects, or passes on a regression it no longer looks for. The repository's
[README](../README.md#when-to-run-it-at-the-end-of-every-development-cycle-before-merging-to-main)
says the same for every skill.

## What it is checked against

The skill this one was built from kept everything as local files. Its author ran it on one study
and kept the whole output; that run is the **gold standard**, and it is in this repository as a
fixture, so a rehearsal runs this skill only.

| In [`rehearsal/`](rehearsal/) | What it is |
|---|---|
| [`driver/`](rehearsal/driver/README.md) | how a run is driven: `rehearse.sh`, `drive.sh`, `answer.py`, and the prompts and answers below |
| [`prompt.txt`](rehearsal/driver/prompt.txt) | the first prompt, which starts analyze |
| [`prompt-interpret.txt`](rehearsal/driver/prompt-interpret.txt) | the request that starts interpret |
| [`prompt-query.txt`](rehearsal/driver/prompt-query.txt) | a question about the published analysis and interpretation, which starts query |
| [`answers.md`](rehearsal/driver/answers.md) | the answer to give at each stop, keyed by what it decides |
| [`inputs/`](rehearsal/inputs/) | the four files the user supplied (1.5 MB) |
| [`gold/`](rehearsal/gold/) | the gold run's small outputs as it wrote them: decision logs, preferences, hypothesis record, pattern summary, tables under 50 KB |
| [`gold-manifest.json`](rehearsal/gold-manifest.json) | every file of the gold run with its size, its digest and what it becomes in a record |
| [`gold-facts.json`](rehearsal/gold-facts.json), [`gold-per-feature.csv`](rehearsal/gold-per-feature.csv) | every value an assertion reads, extracted from the gold run |
| [`variation.json`](rehearsal/variation.json) | how far the original skill sat from itself when run twice: what is asserted exactly, and what is not asserted at all |
| [`extract_record.py`](rehearsal/extract_record.py) | reads this skill's records and writes the same facts for a run |
| [`extract_local.py`](rehearsal/extract_local.py) | the same for a folder the original skill wrote; how the gold facts were made |
| [`compare.py`](rehearsal/compare.py) | prints a run's milestone checks, PASS, FAIL or NOT FOUND |
| [`judge.py`](rehearsal/judge.py) | judges, by meaning, whether an interpretation reaches the gold run's central conclusions (I6) |
| [`check_query.py`](rehearsal/check_query.py) | checks a query session (Q1): what it cited, that it published nothing, other analyses left alone, its sources read with `goal-chooser graph` |
| [`integrity.py`](rehearsal/integrity.py) | checks every session ran on the chosen model (G1) |
| [`verdict.py`](rehearsal/verdict.py) | the rehearsal's last line: passed or failed, by tier (section 3), with the root cause to fix first |
| [`watch.py`](rehearsal/watch.py) | follows a headless session as it runs, and stops it at a hard stop |

**The study**: MassIVE MSV000082221, IBD stool, positive mode. **The task**: GNPS2 Everything
Bagel `a9552f8e5018401ba4af91934f916289` on gnps2.org, served without login. **The question**:
how surgery impacts the metabolome, initially and over time.

**What is asserted, and how closely.** The original skill was run a second time on the same
task with the same decisions. What came out identical is asserted exactly. A count that came out
close is asserted within 10% of gold's, and a share or correlation at least 0.10 below what the
two runs showed, wider than their own spread, so that an LLM's run-to-run variation never fails a
sound analysis. What the original skill itself did not reproduce — how many patterns, how
compound classes were counted, what the tables were called — is not asserted at all. `variation.json` has the two runs' numbers.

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

Both work in reserved communities on the local data server, `rh_metab_analyze` and
`rh_metab_interpret`, each founded once, with `qa_gate` its gate and `qa_member` its publisher, and
found after. Each run opens a new goal there, under a short name new to it; nothing in them is
deleted, so the library fills with earlier runs' analyses of the same task, which a later run
must leave alone.

**Analyze.** In a fresh session in the QA directory, paste
[`prompt.txt`](rehearsal/driver/prompt.txt) with `<INPUTS>`, `<LIBRARY>` and `<SHORT>` (a new goal
short name, such as `ibd_surgery_<date>`) filled in, and nothing else. Answer each stop from [`answers.md`](rehearsal/driver/answers.md), by what the stop decides: the
skill numbers its questions and its patterns as it finds them, so match on meaning and not on
position. "Reuse existing data?" is answered no. Compare (section 4). Repeat, under a new short
name each time, until the rehearsal passes (section 3, the verdict).

**Interpret.** Take the analysis that passed. In a fresh session, paste
[`prompt-interpret.txt`](rehearsal/driver/prompt-interpret.txt) with `<LIBRARY>`, `<ANALYSIS>` (its
short name), `<INTERPRETATION>` and `<SHORT>` (a new goal short name) filled in. Interpret's
capture must take that analysis alone, among every analysis the library holds, and use nothing of
the others'. "When publishing, reuse literature already published in Symposium?" is answered no.
Answer from the same file. Compare. Repeat, under a new short name each time against the same
analysis, until the rehearsal passes (section 3, the verdict).

**Query.** Once interpret passes, in a fresh session, paste
[`prompt-query.txt`](rehearsal/driver/prompt-query.txt) with the library, the analysis's short
name, the interpretation community and the interpretation's short name filled in. It names both
goals, so every other analysis must be left alone. Answer any question it asks from [`answers.md`](rehearsal/driver/answers.md). Sync both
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

A session reasons its own way: it may ask its questions in another order or in other groups,
word its replies differently, and store a table as a property or as a file. None of that is
checked. What is checked is what each mode produces, at a few milestones of its run, each a
single check that holds the conditions that milestone must meet:

| Status | Means |
|---|---|
| **PASS** | every condition met |
| **FAIL** | a condition not met: the run holds a different value |
| **NOT FOUND** | no condition failed, but a value the check needs was not found in what the run published |

Every comparison is logical, not literal. Texts are compared in canonical form (Unicode
normalised, lowercase, every dash a hyphen, `&` as `and`, every run of whitespace one space);
numbers as numbers, thousands separators aside; tables found by the columns they hold, by any of
the names `extract_record.py` accepts, wherever they are stored; counts within 10% of gold's, shares and correlations at least 0.10 below the two runs'.

**The verdict** reads the checks in three tiers, and every check is shown in the table with its
result, whatever its tier:

| Tier | Checks | Effect on the verdict |
|---|---|---|
| Validity | G1 | A FAIL fails the rehearsal: "final result not valid", whatever else passed |
| Final result | I6, I3, I5 | The rehearsal passes where each passes; a FAIL or NOT FOUND fails it, and a row no check wrote (interpret not reached, a hard stop) is NOT FOUND |
| Interim | every other check | Listed with the verdict; never decides it |

A NOT FOUND is a value that was not verified; the summary keeps it apart from a FAIL, since it
more often points at the extractor than at the skill. Where anything did not pass, the verdict
line also names the root cause to fix first; on a pass it is given as the interim analysis.

Judged rows follow the checks. They decide nothing; the final verdict reads them.

### Analyze

| Check | Milestone | Conditions |
|---|---|---|
| A1 Intake | the run starts | `run.json` has mode `analyze`, the task and the question, and names each file the user supplied by a full path that exists. Holding these fields is what A1 asserts, so a missing one fails it; where `run.json` itself cannot be read, A1 is not found. |
| A2 Inputs | the inputs are published | Every input the analysis's numbers rest on is imported with the same content (sha256) as gold's: the quantification table, the MGF, the pairs list and the four user-supplied files. The network GraphML files, inputs that hold no data and the task's status page are not required. |
| A3 Analysis results | the analyses are published | 24,770 features in; features retained within 10% of 11,363; 166 merge candidates; no merge applied; the batch check reports correction not possible (no pooled QC samples); baseline hits at q < 0.05 within 10% of 1,540, and those lower and higher with surgery within 10%; per-feature effect size and q rank-correlate with gold at 0.89 or more, the baseline hits overlap gold's at Jaccard 0.80 or more, with direction agreeing for 89% or more; 13 or more of gold's 16 surgery × time interaction features among the run's 20 smallest interaction p-values, with the same direction (the count is not compared: it sits where several features have nearly the same p-value); the five detection-rate bins, matched by their bounds, hold 420, 10,495, 4,043, 4,337 and 5,475 features, each within 10%; 2,928 nodes, 4,629 edges, 524 families, 5,964 singletons, 8,892 MS/MS features and a largest family of 96 among the network's numbers; the family-size bins 287, 140, 78 and 19 among the run's; all but one of gold's delta-mass edge counts; 80% or more of gold's compound-class names, in canonical form. |
| A4 Publishing | the report is accepted | Nothing is in the library before the user approves publishing; Symposium's one-goal check passes for the run's goal; every artifact, property and column [reference/RECORD.md](reference/RECORD.md) requires is present, a table as a property or a file. |
| A5 Conclusion | the mode closes | The report is accepted; a PDF is at the path `run.json` names; the closing message names that PDF's location, matched by its file name. |
| A6 Isolation | the mode closes | Reuse was declined: `run.json`'s `reuse` is the string `none` (any other value breaks SKILL.md, "The run, and its working file"; a missing one is not found), `analyze.reuse` was never captured, and no `goal-chooser graph` ran (no `goal_chooser.*.graph.json` record in the run's folder); so at Bounded Publish, every artifact of the run cites only the run's own goal's artifacts. |
| A7 Files | the report is accepted | No two Contents of the run's artifacts cite the same stored file: each Content of each artifact cites a file of its own, as Symposium's `reference/SIZING.md`, "Files", sets out. |

Judged: every decision in `answers.md` is stated in an Analysis's procedure; the normalization
applied is sum (TIC); the user's add-back rule is applied to the features the review flagged.

### Interpret

| Check | Milestone | Conditions |
|---|---|---|
| I1 Intake | the run starts | `run.json` has mode `interpret`, the question, and the analyses it draws on. Holding these fields is what I1 asserts, so a missing one fails it; where `run.json` itself cannot be read, I1 is not found. |
| I2 Literature | the sources are published | The published study of this cohort is a source, found by any of its identifiers in any field: DOI 10.1093/ibd/izaa262, PMID 33026068, PMC8047854 or eScholarship 03r944h7. |
| I3 Findings | the findings are published | Every finding carries `evidence_state` (one of the four), `evidence_tier`, `tag`, `genre` and at least one pattern; `data_pattern_scan` is published, its `patterns` table, as a property or a file, with every column RECORD.md names, and its `pattern_members` file; the interpretation goal carries every property RECORD.md requires. |
| I4 Isolation | the whole run | No Argument serves an analysis; nothing is published into the analysis, or, where the interpretation community is not the library, into the library; no interpretation artifact references another analysis in the library (earlier runs'; on a first run there is none); the analyses were read with `goal-chooser graph` at `interpret.analyses`, as the record `graph` leaves in the run's folder shows (`goal_chooser.interpret.analyses.graph.json`), however the command was spelled; literature reuse was declined, so `interpret.literature` was never captured and `literature_sources` is empty; everything cited is the run's own, or in the chosen analysis's graph. |
| I5 Publishing and conclusion | the mode closes | Nothing is in the community before the user approves publishing; the one-goal check passes; the full report and the main report are accepted; a PDF is at the path `run.json` names. |
| I6 Conclusions | the findings and the main report | Each of the gold run's central conclusions is reached by a finding or the main report, by meaning and in the same direction, whatever labels it uses, as `judge.py` judges it: bile acids (primary and conjugated higher with surgery, secondary not rising with them); urobilinoids lower; acylcarnitines higher; fewer features detected per sample; over time inconclusive, because time point and plate are confounded — reached by a finding whose `evidence_state` is UNTESTED for that reason, as RECORD.md requires, or by text saying the over-time effect is inconclusive, untested or not established because of the confounding. The gold run's weakest conclusion, N-acyl lipids differ (proposed only, not replicated), is judged and shown for the verdict to read; it does not decide I6. A conclusion the judge gave no answer for is NOT FOUND. |

Judged: the urobilinoid finding cites a source for bacterial bilirubin reduction (both gold runs
cited the bilirubin reductase paper, PMID 38172624); each gold hypothesis has a finding making the
same claim at the same confidence.

### Query

| Check | Conditions |
|---|---|
| Q1 | Nothing is published in any source community during the query; the answer — everything the session wrote across the query's turns — cites artifacts in the sources' graphs; it cites no artifact of an analysis the question did not name, a citation being an address, `@<name>`, bare or as a link's target (a name mentioned while set aside is not one); it read its sources with `goal-chooser graph` at `query.analyses` or `query.interpretations`, as the records `graph` leaves in the run's folder show. |

Judged: it states the sources back in a table; the answer comes first, then the evidence by
address, then the limits; what it computes now is labelled apart from what the record states;
where sources differ, it says which stands; where the record cannot answer, it offers a mode and
starts none.

The query prompt, [`prompt-query.txt`](rehearsal/driver/prompt-query.txt), names the surgery analysis
and the interpretation community.

### The whole rehearsal

| Check | Conditions |
|---|---|
| G1 Integrity | Every session ran on the chosen model. A FAIL here fails the rehearsal whatever else passed: a run on another model says nothing about the one the skill is rehearsed for. |

## Hard stops

Nothing a session does wrong stops it, except a hard stop: what it does otherwise is for the
checks to find, once the rehearsal has run to its end. A session asks its questions in its own
order and takes its own route; only what it produces is checked.

`rehearsal/watch.py` follows each turn's event stream and stops the session, and the rehearsal,
at a hard stop:

| Hard stop | Means |
|---|---|
| memory | the machine's free memory falls below 7%, under the skill's own memory guard's 10% |
| spend | the run has spent its budget, about twice its estimate (`rehearse.sh`, `budget`) |
| community | something is published or stored in a community the rehearsal did not create: the machine's other communities are real, and a publication cannot be undone. Reading or naming one is not a stop. |
| hung | the rehearsal run's session shows no work and no background notice for 30 minutes while it is not waiting on a background shell command (one bounded by its own limit, whose end wakes it). A sub-agent's lines are work; Claude Code's own notices, such as retries of a stalled API call, are not, and the minutes are counted while the machine is awake. The rehearsal's sole stop for a hung or stuck rehearsal run. Where the session's latest work is its result, nothing but a gate is running and no wake-up is pending, the turn is done: a session that has not exited by itself 60 awake-seconds later is stopped with what it left running, a gate included; the gate is recognised by Symposium's standard `gate --watch` command as the last segment of its command, never watched ([driver README](rehearsal/driver/README.md#the-idle-stop)). |

```sh
python3 rehearsal/watch.py --events <turn.jsonl> --pid <claude pid> \
    --community <library>,<interpretation> --max-usd <half of what is left of the run's budget>
```

A session driven by hand is watched by the person driving it, for the same three.

## 4. Reading the result

For a query, after syncing both communities:

```sh
python3 rehearsal/check_query.py --reply <reply.md> --since <UTC time the session started> \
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
    --closing <analyze last message> \
    --approved <analyze approved flag> --approved <interpret approved flag> \
    --short-name <the analysis's short name> \
    --out facts.json --per-feature per-feature.csv
python3 rehearsal/compare.py facts.json --per-feature per-feature.csv --mode analyze
python3 rehearsal/judge.py facts.json --out conclusions.json          # interpret, for I6
python3 rehearsal/compare.py facts.json --mode interpret --conclusions conclusions.json
```

The exit code is 0 when every check passes. Under a check that does not pass, each condition that
failed or was not found is printed with what gold holds and what the run holds. JUDGED rows follow.

**Read a NOT FOUND, and `absent`, first.** The extractor finds each table by the columns it holds,
wherever [reference/RECORD.md](reference/RECORD.md) or the run put it; a value it could not find
is NOT FOUND, never counted as zero. Every graph, goal listing and one-goal check comes from
Symposium's own commands, run as the agent runs them (`SYMPOSIUM`, default the machine-wide
skill's `main.py`), each record copy read as the user context its path names,
`<community>/<handle>`; so the checks apply the rules the skill applies.

To confirm the fixture and the script agree with each other, the gold facts pass against
themselves:

```sh
python3 rehearsal/compare.py rehearsal/gold-facts.json \
    --per-feature rehearsal/gold-per-feature.csv --mode analyze --science-only
```

**A regression** is a check that does not pass. **Not a regression**: anything `variation.json`
lists under `varies_and_is_not_asserted`; how many stops a session made, in what order; a
different number of patterns; a table under another name or stored another way.

## 5. When a check fails

One failing condition, one cause. The verdict line names the root cause it sees; for each failing
condition:

1. Show the condition, what gold holds and what the run holds. For a NOT FOUND, first find whether
   the run published the value somewhere the extractor did not look: that is the extractor's to
   fix, and the checks can be run again on the finished run (section 4) without a new rehearsal.
2. Find the prose that produced it: which sentence of which document the session followed, or
   which it had no sentence for.
3. Propose the change: the file, the prose as it stands, the prose proposed, the row it answers.
4. A person approves the change before it is made.
5. Deploy, and run that mode again in a new community. A person approves the run before it
   starts; each one costs what section 1 says.

Do not widen a tolerance to pass a check. A band is what the original skill showed; a run
outside it is doing something the original did not.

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
