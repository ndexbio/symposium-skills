# Changelog — symposium-metabolomics

Versions follow [semver](https://semver.org). The release tag is `symposium-metabolomics-v<version>`, and it
is where the version lives: the build stamps it into the zip's name and into the skill's
frontmatter, as `metadata.version`. The repository's
[README](../README.md#building-and-releasing) has the release steps.

## 0.2.0 — 2026-12-03

### Added

- **Analysis scripts run under a memory guard, `scripts/run_limited.py`, on macOS, Linux and
  Windows.** It stops a script and its workers before the machine runs out of memory: below 10%
  free memory, or above half the RAM. The run reports the stop to the user, records it in
  `run.json` as `memory_guard_stops`, and runs the script again only once the user approves a fix.
  Per-feature loops read from arrays (`reference/ANALYZE.md`, "Per-feature loops and memory"); no
  script runs detached. `make test` runs the guard's tests, and CI runs them on Linux, macOS and
  Windows.
- **The rehearsal stops a session that exhausts memory.** The watcher stops a session below 7%
  free memory; on every tripwire it stops the session's whole process group and anything running
  from the run folders or the QA folder (`rehearsal/driver/sweep.py`), and `rehearse.sh` sweeps the
  same after every step. The summary names a memory stop, each process stopped, and each memory
  guard record.

### Changed

- **`reference/ANALYZE.md` and `reference/INTERPRET.md` open with an index of their sections.**
  Neither can be read in one piece. ANALYZE.md's "Stages" lists every stage in order, with the
  steps inside a stage that run by default, such as the feature-merge recommendation and compound
  classification. INTERPRET.md's "Sections" lists its rules, its workflow steps in order, the
  sections read when their situation arises, and its output sections. Each mode starts from its
  index, and reads each section whole before carrying it out; a step is left out only for a reason
  its own section gives, named in the report. Other documents link a section by its heading, and
  `make lint` checks that every such link names a heading that exists.
- **Approving the draft is not approval to publish.** REPORT.md's "The order" asks the user to
  confirm what leaves this machine, as a stop of its own, after the draft is approved and before
  anything is published, as SKILL.md and both modes' stops already set out; the list is shown again
  if the draft changed after it was last shown. The time the draft is approved is written to `run.json` as
  `draft_approved_at`, as the first step of that order.
- **Analyze checks that the analysis is whole before its draft report.** Each stage writes its
  Analysis and outputs to the run folder's `artifacts/`, its procedure naming the ANALYZE.md
  section it carried out and the parameters that section sets; `scripts/check_stages.py` checks
  them against RECORD.md's stage table and names each stage, table, file or citation missing.
  `make test` runs its tests (`tests/test_check_stages.py`).
- **Every analysis imports the task's consensus MS/MS spectra.** The feature-merge evidence takes
  its mirror plots and cosines from the task's MGF, imported as `msms_spectra`; RECORD.md's Imports
  table marks the feature table, the MGF and the task parameters as imported by every analysis,
  each written to `artifacts/` once fetched, and `scripts/check_stages.py` names any that is missing.
- **A pointer never copies a report's text.** A number a report states is copied from the table the
  report links it to (RECORD.md, "Pointers").
- **The closing message is printed by `scripts/closing.py`.** After the line on the space freed,
  the mode pastes its output unchanged: the accepted report's text, links as the record holds them;
  the line on interpretation, or the parked items; and the report files' paths. The working file
  records the full report's path as `full_report_pdf`, and parked items as `parked`, one name per
  item. `make test` runs its tests (`tests/test_closing.py`).
- **The rehearsal checks against what the user did, not what the session recorded.** Publish timing
  compares the record with the time the user first said "Approve and publish", which `drive.sh`
  records once; the closing message is compared line for line with `closing.py`'s output.
  `answers.md` states the baseline as the month-0 samples, no covariates in either model, no
  isotope or in-source-fragment filter, and the add-back as the flagged features the prevalence
  filter alone removed; each answer makes sense without its row's label. It confirms that the
  paper this cohort was published in is the study's own publication. The literature row requires
  that paper; whether the BilR paper is cited is judged. A pointer's source is read from its link
  back, and a copy of rows of a table the source holds as a property matches. The query prompts
  name their communities as Symposium communities.
- **A failed check no longer stops the rehearsal.** `check_analyze`, `check_interpret`,
  `check_shared` and the two queries' checks each record their failing rows, and the steps after
  them run; the summary lists every failing row by check, and the rehearsal ends FAILED. A session
  that fails, or reaches its turn limit, still stops it.
- **The rehearsal ends a session held open only by a `gate --watch`.** `rehearsal/driver/held.py`
  leaves alone a session waiting on any other command it started, such as a long model fit, and
  `make test` runs its tests (`rehearsal/driver/test_held.py`).
- **`make test` makes its own Python environment.** It builds `.venv/` from
  `requirements.lock.txt` on first use, builds it again whenever the lock file changes, and runs
  every test on it; nothing is installed by hand first.
- **The Symposium skill's version is checked.** "Before you start" declares the minimum Symposium
  skill version, `0.4.2`, and runs `/symposium --help --check-min-version` with it; a mismatch is
  passed to the user as a warning, and the run goes on.
- **The README's worked example names the example study's input files**, in `rehearsal/inputs/`.
- **The rehearsal runs from one unattended script.** `rehearsal/driver/rehearse.sh`, with no
  arguments, takes every step — checks, deploy, the communities, analyze, the similar-run check,
  the decoy, both interpret runs and both queries, each read with its check script — on new
  throwaway communities on the local data server, printing each prompt it sends; each stop is
  relayed from `answers.md` by `answer.py`, a question it does not list marked `UNLISTED`. It
  cleans the previous rehearsal's local files, stops on Ctrl-C with its sessions and their gates,
  and ends with a summary, PASSED or FAILED, and the judged rows to read. It installs the QA folder
  with `make deploy-local`. `drive.sh` copies the run folder after every turn; `fetch_files.py`
  fetches the files a record cites; the query prompts take their communities as placeholders.
- **The skill's tests, in `tests/test_skill.py`, read only the skill's own files**, `SKILL.md` and
  `reference/`; `make test` runs them and `scripts/qcrsc.py selftest`. The rehearsal's checkers
  use Symposium through its `/symposium` commands, as the agent does.
- **The skill's Python libraries are in `requirements.txt`**, with their pinned versions in
  `requirements.lock.txt`, at the skill's root: `make test` and the rehearsal's QA folder use them.

## 0.1.0 — 2026-11-17

The first version. Built from the metabolomics interpretation skillset v4.3, which kept its work
as versioned local files; this skill keeps it in Symposium community records. The README is read
in the repository and is not in the zip.

### What it provides

- **Analyze**: one GNPS2 Everything Bagel task and a question into a library community — the
  inputs, each stage of the analysis with the decisions it made, the result tables and figures, a
  hand-off note and a technical report.
- **Interpret**: one or more analyses libraries hold into an interpretation community —
  pointers to what it rests on in other communities, the analyses a hypothesis calls for, findings
  as Arguments, and a main and a full report. It reads only the analyses chosen, and publishes into
  any community the user chooses, a library included.
- **One goal per run**: everything a run publishes serves its own goal alone, and it supersedes
  only its own artifacts, so runs of either mode share a community safely. A run asking what a
  run already in the community asked is stopped with options instead of run again.
- **Query**: a question about what an analysis or an interpretation has published, answered from
  the record alone, with every fact traced to its artifact; it runs nothing and publishes nothing.
- **One way to find this skill's work in a community**, used by every mode: the community the
  user chooses, this skill's goals of the mode sought, and each goal's graph of artifacts.
- **A mode works in its own folder and publishes on approval.** Drafts are revised as often as
  the user asks; nothing reaches a record before the user approves it. Runs, the choice of
  communities and goals, and publishing go through Symposium's `run`, `goal-chooser` and
  `publishing` commands.
- **What a community already holds is reused**: analyze cites inputs by identity and stages by
  their recorded procedure (the reuse table).
- **Interpret reads in isolation**: only the analyses chosen and the literature of the
  literature communities chosen, never another interpretation's work. Literature goes into the
  interpretation community, verified before it is published; a source from another community's
  cache comes in as a pointer.
- **A mode closes** with its report accepted in the record, shown in full, and built as a PDF in
  the run's folder, whose path is the last line.
- `scripts/qcrsc.py`, the batch and drift correction the original shipped, unchanged.

### What changed from the skillset it was built from

- The input folder and its manifest are imports; the decision log is each Analysis's procedure;
  the versioned table and figure folders are the outputs of those Analyses; the hypothesis record
  is the findings; the standing-preferences log is the run's working file.
- Versions of a delivered report are drafts revised before approval. A change after approval
  supersedes.
- The report format is PDF.
- It starts on a request for analysis or interpretation, not on a fixed phrase.

### Requires

The Symposium skill, in a release with the `run`, `goal-chooser` and `publishing` commands
(0.4.2 or later). Python with numpy, pandas, scipy 1.10 or later, a plotting library and a PDF library.

[Install Skill Instructions](../README.md#installing-skill)
