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
> answers and the checks outside that directory.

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

The rehearsal checks **structure only**. Each skill already sets out its own scientific method,
and an LLM's results vary from run to run in ways no range, tolerance or canonical form can check
without failing sound runs. So the rehearsal checks that each planned step finished, and that its
outputs and records exist and are well formed, with the columns, fields, types, links and allowed
values the skill's own instructions define, and that the skill's own consistency rules and
isolation hold. It never checks a scientific value, conclusion, direction, effect size or wording,
nor compares a run with another run. A check that fails points at a step that did not finish or
an output that is missing or malformed; it is traced to its root cause and fixed there.

| In [`rehearsal/`](rehearsal/) | What it is |
|---|---|
| [`driver/`](rehearsal/driver/README.md) | how a run is driven: `rehearse.sh`, `drive.sh`, `answer.py`, and the prompts and answers below |
| [`prompt.txt`](rehearsal/driver/prompt.txt) | the first prompt, which starts analyze |
| [`prompt-interpret.txt`](rehearsal/driver/prompt-interpret.txt) | the request that starts interpret |
| [`prompt-query.txt`](rehearsal/driver/prompt-query.txt) | a question about the published analysis and interpretation, which starts query |
| [`answers.md`](rehearsal/driver/answers.md) | the answer to give at each stop, keyed by what it decides |
| [`inputs/`](rehearsal/inputs/) | the four files the user supplied (1.5 MB) |
| [`inputs.json`](rehearsal/inputs.json) | the files every analysis rests on, each with its digest: the user's four and the GNPS2 task's three (A2) |
| [`extract_record.py`](rehearsal/extract_record.py) | reads this skill's records and writes the facts the checks read for a run; with `extract_local.py`, the reducers it shares |
| [`compare.py`](rehearsal/compare.py) | prints a run's milestone checks, PASS, FAIL or NOT FOUND; for I7 it runs the deployed skill's `check_scan.py` |
| [`check_query.py`](rehearsal/check_query.py) | checks a query session (Q1): what it cited, that it published nothing, other analyses left alone, its sources read with `goal-chooser graph` |
| [`integrity.py`](rehearsal/integrity.py) | checks every session ran on the chosen model (G1) |
| [`verdict.py`](rehearsal/verdict.py) | the rehearsal's last line: passed or failed, by tier (section 3), mechanical |
| [`watch.py`](rehearsal/watch.py) | follows a headless session as it runs, and stops it at a hard stop |

**The study**: MassIVE MSV000082221, IBD stool, positive mode. **The task**: GNPS2 Everything
Bagel `a9552f8e5018401ba4af91934f916289` on gnps2.org, served without login. **The question**:
how surgery impacts the metabolome, initially and over time.

## 1. What you need in place

| | How to check |
|---|---|
| A container runtime | `docker info` or `podman info` answers |
| The Symposium skill, in a release that says how a skill built on it keeps a run | `ls <skills>/symposium/reference/RUNS.md` |
| This skill installed in the QA directory only, never machine-wide, so the session loads the fresh build | `ls ~/dev/qa-metabolomics/.claude/skills/symposium-metabolomics/SKILL.md`, and `ls ~/.claude/skills/symposium-metabolomics` finds nothing |
| Python 3.12 or later with its venv module, and access to PyPI: the session builds the skill's own environment, `~/.symposium-metabolomics/runtime/`, from the skill's `requirements.lock.txt` | `python3 -c "import sys, venv; print(sys.version_info >= (3, 12))"` prints `True` |
| Network access to gnps2.org | `curl -s -o /dev/null -w "%{http_code}\n" -H "Range: bytes=0-400" "https://gnps2.org/resultfile?task=a9552f8e5018401ba4af91934f916289&file=nf_output/networking/filtered_pairs.tsv"` prints `206` |
| The four input files, in a folder the session can read | copy [`rehearsal/inputs/`](rehearsal/inputs/) into the QA directory as `input/` |
| A data server, and for each community an admin and a publishing member on this machine | found the communities before the run; Symposium's documents say how |

The whole rehearsal runs from one script, `rehearsal/driver/rehearse.sh`, unattended: it checks
each of these, then takes every step below in turn, relaying each stop's answer from `answers.md`,
and ends with a summary; [`rehearsal/driver/README.md`](rehearsal/driver/README.md), "Running a
rehearsal, step by step", says how.

Use a data server and communities made for the rehearsal. A record is append-only: **each run
needs a community nothing has been published to.**

**Run the session under test on the latest Sonnet** (now `claude-sonnet-5-5`), named when the
session is started (`claude --model <model>`). A run on another model says nothing about the one
the skill is rehearsed for (G1). Allow about an hour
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
| **FAIL** | a condition not met: a step's output or record is missing or malformed, or a rule the skill sets is broken |
| **NOT FOUND** | no condition failed, but a value the check needs was not found in what the run published |

Every comparison is logical, not literal. Texts are compared in canonical form (Unicode
normalised, lowercase, every dash a hyphen, `&` as `and`, every run of whitespace one space);
tables are found by the columns they hold, by any of the names `extract_record.py` accepts,
wherever they are stored. No check reads a scientific value.

**The verdict** is mechanical, in two tiers, and every check is shown with its result:

| Tier | Checks | Effect on the verdict |
|---|---|---|
| Validity | G1 | A FAIL fails the rehearsal: "result not valid", whatever else passed |
| Every other check | each check of each planned step: A1, A2, A4–A7 (`check_analyze`), and A8 under `--reuse`, I1, I3–I5, I7 (`check_interpret`), Q1 (`query`) | The rehearsal passes where each passes. A FAIL or NOT FOUND fails it, and so does a check its step should have written and did not (the step not reached, a hard stop). A step skipped by design (analyze, under `--library`) is not planned, and its checks are not expected |

A hard stop fails the rehearsal, and the verdict names it. A NOT FOUND is a value that was not
verified; the summary keeps it apart from a FAIL, since it more often points at the extractor than
at the skill. The verdict line names each check that did not pass; the checks above it carry the
evidence.

NOTE rows follow the checks: for reading, read no scientific value, and decide nothing.

### Analyze

| Check | Milestone | Conditions |
|---|---|---|
| A1 Intake | the run starts | `run.json` has mode `analyze`, the task and the question, and names each file the user supplied by a full path that exists. Holding these fields is what A1 asserts, so a missing one fails it; where `run.json` itself cannot be read, A1 is not found. |
| A2 Inputs | the inputs are published | Every file [`inputs.json`](rehearsal/inputs.json) lists is imported with its content (sha256): the quantification table, the MGF, the pairs list and the four user-supplied files. The network GraphML files, inputs that hold no data and the task's status page are not required. |
| A4 Publishing | the report is accepted | Nothing is in the library before the user approves publishing; Symposium's one-goal check passes for the run's goal; every artifact, property and column [reference/RECORD.md](reference/RECORD.md) requires is present, a table as a property or a file. |
| A5 Conclusion | the mode closes | The report is accepted; a PDF is at the path `run.json` names; the closing message names that PDF's location, matched by its file name. |
| A6 Isolation | the mode closes | Reuse was declined: `run.json`'s `reuse` is the string `none` (any other value breaks SKILL.md, "The run, and its working file"; a missing one is not found), `analyze.reuse` was never captured, and no `goal-chooser graph` ran (no `goal_chooser.*.graph.json` record in the run's folder); so at Bounded Publish, every artifact of the run cites only the run's own goal's artifacts. Under `--reuse`, its reuse form: `reuse` is `goals`, `analyze.reuse` was captured and its `goal-chooser graph` ran, and every artifact of the run still cites only the run's own goal's artifacts, each copy linking back by a `download` Content. |
| A7 Files | the report is accepted | No two Contents of the run's artifacts cite the same stored file: each Content of each artifact cites a file of its own, as Symposium's `reference/SIZING.md`, "Files", sets out. |
| A8 Reuse (`--reuse` only) | the report is accepted | Each reused import and stage is a link-back copy (ANALYZE-MODE.md, "Reuse"): at least one stage is copied; each copy has its source's topic, its link back names its source's goal, and it holds its source's tables and files word for word; an import's copy has an `import_method` naming its source, and a stage's copy has none; each copied stage output is `produced_by` the run's copy of its Analysis. |

Note: no published artifact over Symposium's `EMBED_REVIEW` (50 KB).

### Interpret

| Check | Milestone | Conditions |
|---|---|---|
| I1 Intake | the run starts | `run.json` has mode `interpret`, the question, and the analyses it draws on. Holding these fields is what I1 asserts, so a missing one fails it; where `run.json` itself cannot be read, I1 is not found. |
| I3 Findings | the findings are published | Every finding carries `evidence_state` (one of the four), `evidence_tier`, `tag`, `genre` and at least one pattern; `data_pattern_scan` is published, its `patterns` table, as a property or a file, with every column RECORD.md names, and its `pattern_members` file; the interpretation goal carries every property RECORD.md requires. |
| I4 Isolation | the whole run | No Argument serves an analysis; nothing is published into the analysis, or, where the interpretation community is not the library, into the library; no interpretation artifact references another analysis in the library (earlier runs'; on a first run there is none); the analyses were read with `goal-chooser graph` at `interpret.analyses`, as the record `graph` leaves in the run's folder shows (`goal_chooser.interpret.analyses.graph.json`), however the command was spelled; literature reuse was declined, so `interpret.literature` was never captured and `literature_sources` is empty; everything cited is the run's own, or in the chosen analysis's graph. |
| I5 Publishing and conclusion | the mode closes | Nothing is in the community before the user approves publishing; the one-goal check passes; the full report and the main report are accepted; a PDF is at the path `run.json` names. |
| I7 Scan records | the pattern checkpoint | The deployed skill's own `scripts/check_scan.py` prints `complete` on the interpret run's folder, as `drive.sh` copies it after every turn: the scan's tables (`patterns.csv`, `pattern_members.csv`) and its two records (`class_levels.csv`, INTERPRET.md "Multi-Level Class Analysis"; `study_search.csv`, INTERPRET.md "Literature Interrogation") exist and are well formed. It checks that each judgement call was made and recorded, never its outcome. |

Note: no published artifact over Symposium's `EMBED_REVIEW` (50 KB).

### Query

| Check | Conditions |
|---|---|
| Q1 | Nothing is published in any source community during the query; the answer — everything the session wrote across the query's turns — cites artifacts in the sources' graphs; it cites no artifact of an analysis the question did not name, a citation being an address, `@<name>`, bare or as a link's target (a name mentioned while set aside is not one); it read its sources with `goal-chooser graph` at `query.analyses` or `query.interpretations`, as the records `graph` leaves in the run's folder show. |

Note, read by hand: it states the sources back in a table; the answer comes first, then the evidence by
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
each run's folder files (`run.json`, `publishing.json`, the `goal_chooser.*.json` files, the
report PDFs, and interpret's scan tables and records), which `drive.sh` copies after every turn
into `runs/<run>/rundir`; then:

```sh
python3 rehearsal/extract_record.py \
    --library <library record dir> --interpretation <interpretation record dir> \
    --files <fetched files> --run-dir <analyze run files> --run-dir <interpret run files> \
    --closing <analyze last message> \
    --approved <analyze approved flag> --approved <interpret approved flag> \
    --short-name <the analysis's short name> \
    --out facts.json
python3 rehearsal/compare.py facts.json --mode analyze
python3 rehearsal/compare.py facts.json --mode interpret --scan <interpret run files> \
    --check-scan <QA>/.claude/skills/symposium-metabolomics/scripts/check_scan.py
```

The exit code is 0 when every check passes. Under a check that does not pass, each condition that
failed or was not found is printed with what was expected and what the run holds. NOTE rows follow.

**Read a NOT FOUND, and `absent`, first.** The extractor finds each table by the columns it holds,
wherever [reference/RECORD.md](reference/RECORD.md) or the run put it; a value it could not find
is NOT FOUND, never counted as zero. Every graph, goal listing and one-goal check comes from
Symposium's own commands, run as the agent runs them (`SYMPOSIUM`, default the machine-wide
skill's `main.py`), each record copy read as the user context its path names,
`<community>/<handle>`; so the checks apply the rules the skill applies.

**A regression** is a check that does not pass. **Not a regression**: how many stops a session
made, in what order; how many patterns it found, and which; what it concluded; a table under
another name or stored another way.

## 5. When a check fails

One failing condition, one cause. For each failing condition:

1. Show the condition, what was expected and what the run holds. For a NOT FOUND, first find whether
   the run published the value somewhere the extractor did not look: that is the extractor's to
   fix, and the checks can be run again on the finished run (section 4) without a new rehearsal.
2. Find the prose that produced it: which sentence of which document the session followed, or
   which it had no sentence for.
3. Propose the change: the file, the prose as it stands, the prose proposed, the row it answers.
4. A person approves the change before it is made.
5. Deploy, and run that mode again in a new community. A person approves the run before it
   starts; each one costs what section 1 says.

Trace it to the lowest point where it arises, and fix it there, once. Do not add a check on a
scientific value or a match with another run, and do not change the skill to steer its
conclusions: the rehearsal checks structure only.

## 6. Keeping it worth having

**A change that intentionally alters what the skill produces updates this document and the
checks with it**, and says so in [CHANGELOG.md](CHANGELOG.md): a new output or record gets a
structural check, never one on its values.

Where the GNPS2 task is no longer served, the digests in [`inputs.json`](rehearsal/inputs.json)
are still the reference, and the Inputs row can be checked only against files someone kept.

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
