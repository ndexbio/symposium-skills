# symposium-metabolomics

An agent skill that takes an untargeted LC-MS/MS metabolomics study from a
[GNPS2](https://gnps2.org) Everything Bagel task to biological findings, and keeps all of it in
[Symposium](https://github.com/ndexbio/symposium) community records.

It works in three modes: two end in a record, and one answers from it.

**Analyze** takes one GNPS2 task and a question. It fetches the task's feature table, spectra,
annotations and molecular network; checks internal standards, feature merges and batch effects;
filters, normalizes and tests; and describes detection rates and the molecular network. Every
decision that matters is put to you with a recommendation. It leaves in a **library community**
the inputs, each analysis with the decisions it made, the result tables and figures, and a
technical report. It stays technical: no biology.

**Interpret** takes one or more analyses that libraries hold. It evaluates every pattern in
them, stops for you to choose which to pursue, then follows each through the molecular network,
the literature and further analyses you approve, and challenges what it finds. It reads only the
analyses you choose and, where you choose to reuse published literature, the literature of the
communities you name as its literature cache —
never another interpretation's findings, so no earlier interpretation steers it. It leaves in an **interpretation
community** each finding as an Argument anyone can check or contest, and two reports, a short
main one and a full one.

**Query** answers a question about what analyses or interpretations have already published, from
the record alone, across as many communities as the question names. It asks only for what the
question leaves open, answers with every fact traced to the artifact it comes from, and runs
nothing and publishes nothing.

A lab analyses a task once. Any member can then interpret it, any number of times, without
fetching or processing the data again. Each run is a goal of its own and publishes only for that
goal, so a community can hold analyses and interpretations side by side: interpret into the
library itself, or into any other community you choose. The analysis is only ever read.

If you ask for a run that already exists in the community you pick — the same task and
question, or the same interpretation of the same analysis — the skill says a similar run exists
and offers to answer questions about it, to start a new run under a short name of its own, or
to stop. It never runs a mode again over an existing goal.

## System requirements

| What | Needed for | How to check |
|---|---|---|
| The **Symposium skill**, installed alongside this one, in a release that says how a skill built on it keeps a run and how goals and their graphs are read | every mode | `ls ~/.claude/skills/symposium/reference/RUNS.md ~/.claude/skills/symposium/reference/GOAL_GRAPH.md` (or the same paths under your agent's skills directory). Releases: [ndexbio/symposium](https://github.com/ndexbio/symposium/releases) |
| **Python 3.9 or later** with **numpy**, **pandas**, **scipy 1.10 or later**, a plotting library and a PDF library | analyze and interpret | `python3 -c "import numpy, pandas, scipy, matplotlib, reportlab; print(scipy.__version__)"` |
| statsmodels, scikit-learn, openpyxl, networkx | most studies' models, and spreadsheet inputs | `python3 -c "import statsmodels, sklearn, openpyxl, networkx"` |
| **Network access to gnps2.org** | analyze | `curl -s -o /dev/null -w "%{http_code}\n" https://gnps2.org/` prints `200` |
| A reachable **Symposium data server** | every mode | the Symposium skill reports the sessions this machine holds |
| A **library community** | analyze, to publish to it; interpret and query, to read it | you hold a member's session in it |
| An **interpretation community** you can publish to | interpret; query reads it | you hold a member's session in it, or can found one |
| The **GNPS2 connector**, optional | chromatograms and per-feature spectra | the skill says in its first message whether it is connected |

Analysis scripts run under a memory guard, `scripts/run_limited.py`. It stops a script when the
machine's free memory falls below 10%, or when the script and its workers use more than half the
RAM, and the skill then tells you what it stopped and why.

Install the Python libraries with:

```sh
python3 -m pip install -r requirements.txt
```

`requirements.txt` lists them; `requirements.lock.txt` pins the versions the rehearsal's QA folder
uses.

Where there is no data server or community yet, the Symposium skill takes you through standing
one up, founding a community and joining it.

## Installing

Download `symposium-metabolomics_skill-<version>.zip` from this repository's
[releases](https://github.com/ndexbio/symposium-skills/releases) and unzip it into your agent's
skills directory, beside the Symposium skill:

```sh
unzip symposium-metabolomics_skill-<version>.zip -d ~/.claude/skills
```

Use `~/.agents/skills` for an agent other than Claude, or `<folder>/.claude/skills` to install
it for one folder only. The zip holds what the agent reads — `SKILL.md`, `reference/` and
`scripts/` — and the licence; this README is read here, in the repository.

## Starting a mode

You start a mode by asking for what you want, in your own words. The skill's first line says
which mode is starting, before it does anything.

| The user | Mode | Example |
|---|---|---|
| gives a GNPS2 task and asks for it to be processed, analysed or checked | analyze | "Analyze GNPS2 Everything Bagel task `<id>` for our library `<community>`: how does surgery affect the metabolome?" |
| asks what an analysis means, for hypotheses, or to interpret, naming or implying an analysis already in a library | interpret | "Interpret the surgery analysis in `<library>` and publish into `<community>`." |
| gives a task and asks a biological question in one prompt | analyze, then stop | "Investigate this IBD study, task `<id>`: how does surgery affect the metabolome?" |
| asks about what an analysis or interpretation already published, without asking for new work | query | "Given the analysis `ibd_surgery_metabolome` in `<library>` and the interpretation in `<community>`, how strong is the bile-acid evidence?" |
| asks to resume or continue a run | the run's own mode, carried on where it stopped | "Resume the metabolomics skill.", "Continue my surgery analysis.", "Carry on publishing." |
| says none of these clearly | ask | a list: each free run to resume, a new analysis, a new interpretation, a question about published work |

Three things hold whichever way you ask:

- **Analyze never runs on into interpretation.** It closes by telling you interpretation is
  available, and waits to be asked.
- **Interpret needs at least one analysis that is in a library.** It asks which community holds
  it and lists the analyses there; you pick one or more, and may add another community. Where a
  community holds none, it says so and offers to run analyze.
- **Nothing is published until you approve it.** Each mode works in a folder of its own on your
  machine, shows you its draft report, and changes it as often as you ask.

### Worked example: analyze

The example's study is in this repository: its four input files are in
[`rehearsal/inputs/`](rehearsal/inputs/) — the sample metadata, the run order, the curated
annotations and the study's clinical metadata. Copy that folder to one your session can read, here
`~/ibd/`, and name the files as they are named there.

```
You    Analyze GNPS2 Everything Bagel task a9552f8e5018401ba4af91934f916289 into our library
       ibd_library. I want to know how surgery impacts the metabolome, both initially and over
       time. Metadata is in ~/ibd/gnps_metadata_MSV000082221.tsv, run order in
       ~/ibd/CMI_IBD_fecal_metadata_ms_positive.xlsx, annotations in
       ~/ibd/eb_curated_annotations_MSV000082221.tsv.
       Internal standards were sulfamethazine and sulfadimethoxine.

Skill  Starting analyze: GNPS2 task a9552f8e… into the library community ibd_library.
```

It then stops for you at these points, and at each one tells you what it recommends and what the
alternatives would change:

| Stop | What you are asked | A typical answer |
|---|---|---|
| Reuse | "Reuse existing data?"; with yes, the earlier analyses to reuse, then, where they hold work on this task, which stages to reuse and which to redo | *No.* |
| Design and data | how the comparison is defined, which samples are in scope, whether the table is raw, which files to use | *1. Approved. 2. Crohn's only. 3. Yes, it is raw.* |
| Processing | merges, blank filter, prevalence filter, normalization, how zeros are handled | *Go with your recommendations; no internal-standard normalization.* |
| Review | features removed that may deserve adding back; which technical follow-ups to run | *Add back those removed by the prevalence filter only. Run the first two follow-ups.* |
| Draft report | the technical report's draft file, by its path; ask for any change | *Approved.* |
| What leaves this machine | your question as it will be published, and each file of yours that will be stored with the community | *Yes, publish.* |

When you approve, it publishes to the library and closes:

```
Skill  The run's folder freed about 818 MB.

       Interpretation of these results is available on request.

       Report file: /Users/you/.symposium-metabolomics/runs/ibd_surgery_metabolome_20261117T170000Z/ibd_surgery_metabolome_analysis_20261117T181502Z_ibd_library.pdf
```

### Worked example: interpret

```
You    Interpret the surgery analysis in ibd_library and publish the findings into ibd_surgery.

Skill  Starting interpret: the surgery analysis in ibd_library, publishing into ibd_surgery.
```

| Stop | What you are asked | A typical answer |
|---|---|---|
| Intake | the analyses (another community?); whether to reuse literature already published, and with yes, the literature communities, starting as `ibd_surgery`, whose papers it looks in first; the question; the defaults: audience, evidence thresholds, feature scope, report length, the three molecular-network questions | *No other community. No. Approved for all.* |
| Pattern checkpoint | every pattern it found, each evaluated, and which to pursue | *Go with your recommendations, and pursue the detection pattern too.* |
| Further analyses | each group of analyses a hypothesis calls for, with what each outcome would mean | *Yes to the plate-adjusted model and the anatomy model.* |
| Draft reports | the main and the full report's draft files, by their paths; ask for any change | *Approved.* |
| What leaves this machine | your request as it will be published | *Yes, publish.* |

It closes the same way, with its two report files' paths as the last two lines:

```
       Full report file: /Users/you/.symposium-metabolomics/runs/ibd_surgery_metabolome_interpretation_20261118T080000Z/ibd_surgery_metabolome_interpretation_full_20261118T093011Z_ibd_surgery.pdf
       Report file: /Users/you/.symposium-metabolomics/runs/ibd_surgery_metabolome_interpretation_20261118T080000Z/ibd_surgery_metabolome_interpretation_20261118T093011Z_ibd_surgery.pdf
```

## From analysis to interpretation

- **In the same session:** when analyze closes, say *interpret it* (and name the interpretation
  community). It starts a new run with the library already known.
- **In a later session:** ask to interpret the analysis. It asks which community holds it, lists
  the analyses there, and takes your choice; name the library and the analysis to skip the
  questions.
- **A colleague's analysis:** you need a session that can read the library, and one that can
  publish to an interpretation community, which may be the library itself. Nothing the
  interpretation publishes belongs to the analysis: the papers it finds, and everything else it
  makes, serve the interpretation alone.
- **A second question on the same data:** ask analyze for it, and answer yes to reusing existing
  data, choosing the first analysis. It shows you which stages it will reuse and which it will run
  again for the new comparison. Each reused stage is published again as a link-back copy of the
  first analysis's, so the new analysis's record is whole on its own; only the stages run again
  are computed.
- **A second interpretation of the same analysis:** ask a different question, under a short name
  of its own. It reads nothing of the first interpretation but, where you choose to reuse it, its
  literature; asking the same
  question again is stopped as a similar run, with the offer to query the first instead.
- **Several analyses at once:** name them, or pick them from each community's list. Each is
  interpreted on its own data first, and claims across them are made only on compounds and
  classes matched by annotation, never by pooling their statistics.

## When things are not straightforward

| What happens | What the skill does |
|---|---|
| Your request could mean either mode | asks, with a list |
| The community you name holds no analysis | says so, and offers another community or to run analyze |
| You ask for a run that already exists there | says a similar run exists, and offers a query, a new run under a short name of its own, or to stop |
| The analysis you are interpreting has since been superseded | tells you when the run is next taken up, and asks whether to carry on or start from the newer one |
| A session ends partway | the next session lists the runs on this machine, each with the stage it reached; pick one to resume |
| Another session is working the run | lists it as in use; it is that session's to work |
| gnps2.org is not reachable | says so, tries the browser, then asks you to attach the files |
| There are no pooled QC samples | reports that batch correction is not possible, and why |
| The gate refuses something | tells you what the gate said, and stops; what to change is your decision |
| You want a change after publishing | publishes a correction that supersedes the earlier artifact and says what changed |

## What ends up where

| | Where |
|---|---|
| Inputs held at gnps2.org | cited at gnps2.org from the library, with the digest of what was fetched |
| Inputs you supplied | stored with the library, with your confirmation |
| Each analysis and its decisions | the library |
| Result tables and figures | the library; large tables as files the record cites |
| Literature sources | the interpretation community; a paper found in another literature community comes in as a copy linked back to it |
| Findings, and the analyses a hypothesis called for | the interpretation community |
| Which run each thing belongs to | its goal, named on every artifact; runs of either mode can share a community |
| Reports | the community of the mode that wrote them, and a PDF on your machine |
| Work in progress and drafts | `~/.symposium-metabolomics/` on your machine |

## Batch and drift correction

Where a study has pooled QC samples, injection order and batch labels, analyze checks whether
correction is needed and corrects only if it is, with `scripts/qcrsc.py`: a Python
implementation of QC-based robust spline signal correction (Dunn et al. 2011, Nat Protoc 6:1060;
Broadhurst et al. 2018, Metabolomics 14:72), validated against QC:MXP on one dataset. It is not
QC:MXP. It scores every QC with a model that never saw it, so the numbers it reports are
held-out.

```sh
python3 scripts/qcrsc.py selftest
```

## Authors

Original author: Hannah Heath, PhD, UC San Diego, Dorrestein Lab. Contributing author: Shawn
Reuland.

## Licence

MIT. See `LICENSE`.
