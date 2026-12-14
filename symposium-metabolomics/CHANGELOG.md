# Changelog — symposium-metabolomics

Versions follow [semver](https://semver.org). The release tag is `symposium-metabolomics-v<version>`, and it
is where the version lives: the build stamps it into the zip's name and into the skill's
frontmatter, as `metadata.version`. The repository's
[README](../README.md#building-and-releasing) has the release steps.

## 0.2.0 — 2026-12-03

Needs Symposium Skill 0.4.3, with `goal-chooser graph` and its goal isolation levels, and
`publishing start --size-classes` with `reference/SIZING.md`.

### Added

- **Each call site states its goal isolation level**, Symposium's, and restates none of its rules:
  `interpret.analyses` at Open Read, fixed; `query.analyses` and `query.interpretations` at Sealed
  Read; `analyze.output` and `interpret.output` at the levels their reuse answers set. Every read
  call site's input is the set `goal-chooser graph` gives.
- **Each read call site reads its set as Symposium sets out for reading an input set**, never
  the whole set into context at once: query searches it for the question's terms;
  `interpret.analyses` and `analyze.reuse` iterate over it in batches; the literature cache is
  looked up by DOI.
- **Analyze asks "Reuse existing data?"** before anything is read: no, and it imports and computes
  everything for its own goal (Open Read, Bounded Publish); yes, and the analyses to reuse, one
  or more goals in one or more communities, are captured at the new call site `analyze.reuse`
  (Open Read, Captured Publish). A request that already names them is not asked again. The reuse
  table is built only from what `analyze.reuse` captured, never from a scan of the library.
  Recorded in `run.json` as `reuse`.
- **Interpret asks "When publishing, reuse literature already published in Symposium?"**: no, and
  `interpret.literature` is skipped and every paper is published fresh; yes, and the literature
  cache is captured as before. It replaces the cache's own explanation at intake.

- **Analysis scripts run under a memory guard, `scripts/run_limited.py`, on macOS, Linux and
  Windows.** It stops a script and its workers before the machine runs out of memory: below 10%
  free memory, or above half the RAM. The run reports the stop to the user, records it in
  `run.json` as `memory_guard_stops`, and runs the script again only once the user approves a fix.
  Per-feature loops read from arrays (`reference/ANALYZE.md`, "Per-feature loops and memory"); no
  script runs detached. `make test` runs the guard's tests, and CI runs them on Linux, macOS and
  Windows.
- **The skill builds its own Python environment.** `scripts/runtime.py` builds
  `~/.symposium-metabolomics/runtime/` from `requirements.lock.txt`, which the zip now holds, on
  first use and again whenever the lock changes, under a build lock that an ended builder's process
  gives up. The memory guard runs every script on that environment's Python, and every inline
  Python command uses it too. The host needs only Python 3.12 or later with venv, and access to
  PyPI the first time. `requirements.lock.txt` pins final releases only, resolved on Python 3.12.
  `make test` builds the zip first and ends by installing the skill from it and running a probe and
  `qcrsc.py selftest` on a bare Python; CI runs the runtime's tests on Linux, macOS and Windows.
- **The rehearsal stops a session that exhausts memory.** The watcher stops a session below 7%
  free memory; on every tripwire it stops the session's whole process group and anything running
  from the run folders or the QA folder (`rehearsal/driver/sweep.py`), and `rehearse.sh` sweeps the
  same after every step. The summary names a memory stop, each process stopped, and each memory
  guard record.
- **What a run publishes is sized.** `reference/size_classes.json` classes each artifact's
  properties under the rules of Symposium's `reference/SIZING.md`, and both modes pass it to
  `publishing start --size-classes`. Every `data_*` table, analyze's and interpret's alike (the
  pattern scan among them), and a report's body over its limit is held as a file in the
  community's `files` collection and cited from a `<part>_download` Content. A Ground cites a
  table only through a pointer, this run's own tables included, built from the approved drafts;
  pointers and sources stay embedded, and a pointer that copies a whole large table is refused, to
  be narrowed to the rows the finding turns on. A link to a table addresses its artifact as a
  whole, naming its rows in the text, whether or not the table moved.
- **Each report and each conjecture has a summary** of at most 3 KB, a file beside its artifact
  file (`<artifact name>.summary.md`), never a property; a report's is drafted beside the report
  as `<draft>_summary.md` and approved with it. It becomes the artifact's `text` where the body is
  held as a file; nothing else of an artifact changes when it is published, so the stage tables
  named `summary` are published as built.
- **Markdown and PDF** (REPORT.md, "The report file"): each report's Markdown is held on the data
  server, as its `text_download`, for agents and readers of the record; its PDF stays in the
  run's folder, for people, built from that Markdown checked against its digest.

### Changed

- **Every artifact is found by the goal it serves and its exact topic**, read by `scripts/names.py`
  as RECORD.md, "Names", sets it out, under the short name of the goal its `serves_goals` names:
  `check_stages.py`, `closing.py` and the rehearsal never take a topic for another whose name
  contains it (`data_pattern_scan` for `pointer_data_pattern_scan`, `report` for
  `source_<key>_case_report`), nor one goal's artifact for another's, whatever their short names
  share. The run's goal and short name are read from its `publishing.json`.
- **A reused import or stage is published as a link-back copy under its own topic**
  (ANALYZE-MODE.md, "Reuse"), in the library or from another community alike: `input_<key>`,
  `analysis_<stage>` and `data_<stage>`, serving the run's goal, word for word, linking back to the
  source: its `download` Content names the source's community and goal; an import's copy carries an
  `import_method`, and a stage's copy carries none and is published by the analyst. An analysis's graph therefore holds every stage it rests on, and an interpretation reads
  a reused stage, its tables and its procedure, as any other; a large copied table moves to a file
  as any `data_*` table. `check_stages.py` checks every stage and input, copies included; its
  `--reused` is gone. The reuse table shows each reused stage's decisions, which its approval
  approves; a stage the user would decide otherwise is redone, with each stage that takes its
  outputs; a stage and what it rests on come from one goal, which the table names; where the
  chosen analyses hold nothing on the task, the run says so and computes everything. `dataset` and
  `experimental_design` are stated in the first Analysis the run carries out itself, a copy's
  describing its source, and `check_stages.py` reads them only there. The rehearsal's `--reuse <community>/<goal>` runs the whole rehearsal with
  analyze reusing that analysis; its checks add A6's reuse form and A8, that each reused import
  and stage is a link-back copy of its source, word for word.
- **Batch is read from the run-order file's plate or batch columns**, by their distinct values,
  never from a sheet or file name, and the batch definition is confirmed with the design before
  any statistics (ANALYZE.md, "Determine experimental structure", "Inputs").
- **The design against batch is checked with or without pooled QCs**: `qcrsc.py design` writes the
  group-by-batch and time-by-batch tables and each one's association with batch, wherever run
  order and batch exist; `group_by_batch` is required in `data_batch` unless the batch check says
  there is no run order or batch, and `check_stages.py` checks it that way.
- **The pattern scan's tables are written as the scan is made** (`patterns.csv`,
  `pattern_members.csv`), and `data_pattern_scan` is built from them, never from a report.
- **The pattern scan runs the class sets of Multi-Level Class Analysis**: for each class with a
  signal or bearing on the question, its sets at every level that applies, defined from chemistry
  and tested over all members with both set tests. `patterns.csv` records each pattern's `level`,
  `self_contained_p` and `competitive_p` (INTERPRET.md, "Phase 1 — Emerging Patterns
  Checkpoint"; RECORD.md, "Pattern scan").
- **Interpret's reading map is INTERPRET-MODE.md, "Carry out interpret"**: each step links the
  INTERPRET.md and REPORT.md sections it reads, and the section says how those two documents are
  read, a section at a time. INTERPRET.md's "Sections" list is removed.
- **`check_scan.py` checks the pattern scan's tables before the checkpoint**: the columns, the level
  names, the tiers and both set tests, as INTERPRET.md sets them.
- **Interpret's two judgement calls each leave a record**, written as the call is made, beside
  the scan's tables: `class_levels.csv` (INTERPRET.md, "Multi-Level Class Analysis"), a row for
  each sub-class level of each class the scan takes in, `tested` with its patterns and the
  chemistry of its sets, or `not applicable` with a reason; and `study_search.csv` (INTERPRET.md,
  "Literature Interrogation", whose search for the study's own publications now lists its five
  routes), a row for each search, with what it found or `none`. `check_scan.py` checks that both
  are there and well formed before the checkpoint, never what they hold.
- **A pattern at "Individual features" takes a single-feature tier** (Established statistically or
  Nominal feature signal) in `check_scan.py`, not a pattern tier.
- **The rehearsal checks structure only** (REHEARSAL.md, "What it is checked against"): that each
  planned step finished and its outputs and records exist and are well formed, never a
  scientific value, conclusion or match with another run. A3 (the analysis's numbers against the
  gold run), I2 (the cohort's paper among the sources), I6 (the gold run's conclusions) and every
  JUDGED row that read a gold value are removed, with `judge.py`, `gold/`, `gold-facts.json`,
  `gold-manifest.json`, `gold-per-feature.csv` and `variation.json`; the rows left for reading
  are NOTE rows. A2 reads the input digests from `rehearsal/inputs.json`. New I7: the deployed
  skill's `check_scan.py` prints `complete` on the interpret run's folder, whose scan tables and
  records `drive.sh` now copies.
- **The rehearsal's verdict is mechanical, with no interim tier and no root-cause agent**: G1 for
  validity, and every check of each planned step decides; a check its step should have written
  and did not is NOT FOUND; a hard stop fails the rehearsal and is named. A failure is traced to
  its root cause outside the rehearsal.
- **The rehearsal's answers.md row I6 names exactly what it decides.**
- **Report tier labels are the tier table's names** (REPORT.md, "Statistics Notation in
  Reports"): Established statistically or Nominal feature signal for a single feature;
  Established, Family or class trend, or No evidence beyond noise for a pattern.
- **RECORD.md says what a run reads while it builds the record**: its input set, the composite
  graph `goal-chooser graph` gives for the goals the user chose at its read call sites, and its own goal's
  artifacts in its run folder; of a record copy, only the files the graph names, never the
  folder listed or searched, an example's form included.
- **Rehearsal:** the relay answers in `answers.md`'s own words, from the mode's sections with the
  run's facts filled in and the conversation so far, checked in code and logged as RELAY DRIFT
  where it strays; the verdict is decided
  by tier (validity G1; final result I6, I3, I5; the rest interim); the record's normalization is
  read from the processing stage's decision record; the judge reads an implied conclusion as reached.
- **`run.json`'s fields are fixed by name and type** (SKILL.md, "The run, and its working file"):
  `mode`, `task` as `{"id", "host"}`, `question`, and for analyze `reuse`, exactly `"none"` or
  `"goals"`, what `analyze.reuse` captured staying in its response file.
  `scripts/check_stages.py` checks them before the analyze draft.
- **The rehearsal judges what a run produced, not how it was worded or run.** What a session read
  through `goal-chooser graph` is taken from the records `graph` leaves in the run's folder, not
  from command text; a query's answer is everything the session wrote across its turns, and it fails only
  on an address citation of an analysis the question did not name; `reuse`,
  the mode, evidence states, genres and class names are compared in canonical form, tables keyed
  by the column RECORD.md names; I6 reaches "over time inconclusive" by a finding UNTESTED for
  that reason, as RECORD.md requires; and the relay's yes-or-no answers are read by their
  meaning.
- **Reports reach the user as file paths.** No report's text is put in the conversation. The
  draft stop offers each draft by its file in the run's folder, under a fixed name
  (REPORT.md, "The report file", "Draft files"); the closing message is the space freed, then what
  `scripts/closing.py` prints: the interpretation line or the parked items, and the report files'
  paths, `Report file:` last; a finished run is offered by its paths. The draft stop and the
  closing message follow REPORT.md alone, not the response structure of every other message.
- **The statistics design is the user's decision** (ANALYZE.md, "10.10 User decision"): before any
  test runs, analyze shows each comparison's samples, every subject with more than one sample or
  with samples in different groups, how those samples are treated, the model and test, covariates
  and the testing family, each with a recommendation. Correlated observations are never treated
  as independent, collapsed or dropped without that decision.
- **The rehearsal's bile-acid conclusion is the gold run's own** (I6): primary and conjugated bile
  acids higher with surgery, and secondary bile acids not rising with them.
- **The publishing stop asks for its own yes.** Only a yes given at the stop approves publishing;
  an earlier answer about the question or a file is shown there, not taken as the yes. The goal's
  question is defined once, in the role table.
- **A goal's `text` is the question word for word and nothing else.** What Symposium's
  `ResearchGoal` and the principal's charter ask a goal to state, its scope, what would count as
  success and that a bounded negative is a complete result, goes in its `description`.
- **A similar run is found by its goal's name and properties alone**; its report is no longer
  opened, and a new run cites none of its work unless it is chosen for reuse. Step 4 syncs and, on
  resuming, reads only the run's own goal's artifacts; a correction's report names the artifact it
  corrects; a superseded analysis taken up on resuming is captured again at `interpret.analyses`.
  A query searches nothing outside the record; outside sources are a new request.

- **Interpret stops only where the skillset it was built from stops.** Its stops are intake, the
  pattern checkpoint, each group of further analyses, the draft reports and what leaves this
  machine (`reference/INTERPRET-MODE.md`, "Where interpret stops and asks"). A paper it cannot
  fully access is put to the user at the next of them; the rest it decides itself and reports.
- **The interpret checks no longer compare copied tables by value or the closing message word
  for word.** I3 and I5 keep their other conditions; the rehearsal's verdict rests on the
  interpretation reaching the gold run's central conclusions (I6).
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
  records once.
  `answers.md` states the baseline as the month-0 samples, no covariates in either model, no
  isotope or in-source-fragment filter, and the add-back as the flagged features the prevalence
  filter alone removed; each answer makes sense without its row's label and names no other row's. It confirms that the
  paper this cohort was published in is the study's own publication. A pointer's source is read
  from its link back. The query prompts name their communities as Symposium communities.
- **The detection-rate table states the samples it counts.** The first decision breakdown names
  their population, visits and number; a study followed over time counts every visit of the
  primary population (ANALYZE.md, "Detection-Rate Bins and MS/MS Match Rate").
- **Interpret searches for the study's own publications first.** The Phase 1 scan does it before
  any other literature search, and its output names what was found or the searches run.
- **Every finding names at least one pattern.** An assessment names each pattern it checks
  (RECORD.md, "A finding").
- **`run.json` names each file the user supplied by its full path**, so a later step reads it
  from there, whatever folder it runs in.
- **Approving the draft takes in what the user says with the approval.** Changes and decisions
  given with it go into the draft before anything leaves the machine (REPORT.md, "The order").
- **The closing message is the run's last.** Before it, the run stops the gate and anything else
  it started in the background (REPORT.md, "The order").
- **The rehearsal checks what each mode produces at its milestones, and lets a session reach it
  its own way.** About forty literal rows are now a few milestone checks (REHEARSAL.md, "3. The
  expectations"): A1–A5 for analyze, I1–I6 for each interpretation,
  Q1 for each query and G1 for the whole rehearsal, each PASS, FAIL or NOT FOUND. Every comparison
  is logical: texts in canonical form, numbers as numbers, tables found by their columns wherever
  they are stored, detection bins by their bounds; a value the extractor cannot find is NOT FOUND,
  never zero. I6 asks a separate agent, by meaning and whatever labels are used, whether
  the gold run's five central conclusions are reached; its sixth, weakest, is shown, not decisive
  (`rehearsal/judge.py`). The mode lines, run-state and goal-chooser rows
  are gone, as are the turn limits.
- **Only a hard stop ends a rehearsal early.** `rehearsal/watch.py` stops a session for low
  memory, for a run that has spent its budget (about twice its estimate), for publishing into
  a community the rehearsal did not create, or for a rehearsal run hung: its session showing no
  work and no background notice for 30 minutes while not waiting on a background shell command,
  Claude Code's own notices, such as API retries, not counting as work, and the minutes counted
  while the machine is awake. Claude Code waits for a turn's background work after its reply up to `BACKGROUND_WAIT_CEILING_MS` (30 minutes by default, 10 to 60 allowed, refused by preflight otherwise), passed to it with `--settings`. That idle check is the sole stop for a hung or stuck rehearsal run,
  decided from Claude Code's event stream (2.1.288 or later), the only agent the rehearsal
  supports; where the session's latest work is its result, nothing but a gate is running and no
  wake-up is pending, the turn is done, and a session that has not exited by itself 60 seconds
  later is stopped with what it left running, a gate included; the gate is recognised by
  Symposium's standard `gate --watch` command as the last segment of its command, never watched; whether a session ran on
  another model is the integrity check, G1 (`rehearsal/integrity.py`). Checks never stop the
  rehearsal; a step whose prerequisite was not produced is NOT REACHED, and every other step runs.
  It ends with every check's result and one verdict line (`rehearsal/verdict.py`), by tier:
  failed where G1 fails; else passed where I6, I3 and I5 pass, with the interim checks listed;
  where anything did not pass, a separate agent names the root cause to fix first.
- **`make test` makes its own Python environment.** It builds `.venv/` from
  `requirements.lock.txt` on first use, builds it again whenever the lock file changes, and runs
  every test on it; nothing is installed by hand first.
- **The Symposium skill's version is checked.** "Before you start" declares the minimum Symposium
  skill version, `0.4.2`, and runs `/symposium --help --check-min-version` with it; a mismatch is
  passed to the user as a warning, and the run goes on.
- **The README's worked example names the example study's input files**, in `rehearsal/inputs/`.
- **The rehearsal runs from one unattended script.** `rehearsal/driver/rehearse.sh`, with no
  arguments, takes every step — checks, deploy, analyze, interpret and the query (with
  `--library <community>/<goal>` naming an existing analysis, from interpret on), each read with
  its check script — each run a new goal in a reserved community on the local data server,
  `rh_metab_analyze` and `rh_metab_interpret`, founded by the preflight the first time and found
  after, the short name carrying the rehearsal's name; one rehearsal of the skill runs at a time,
  under a lock. The answers decline analyze's reuse and interpret's literature reuse; A6, I4 and
  Q1 check each run's isolation: the run's `goal-chooser graph` calls, read from its events, and
  every citation within its levels; the run's artifacts and fetched files are its goal's graph's,
  and the interpretation is chosen by its short name. The library fills with earlier runs'
  analyses, which interpret and the query must leave alone; it prints each prompt it sends; each stop is
  relayed from `answers.md` by `answer.py`, a question it does not list marked `UNLISTED`. It
  cleans the previous rehearsal's local files, stops on Ctrl-C with its sessions and their gates,
  and ends with a summary of every check and the verdict. It installs the QA folder
  with `make deploy-local`. `drive.sh` copies the run folder after every turn; `fetch_files.py`
  fetches the files the given goals' graphs cite; the prompts take their communities and goals as placeholders.
- **The skill's tests, in `tests/test_skill.py`, read only the skill's own files**, `SKILL.md` and
  `reference/`; `make test` runs them and `scripts/qcrsc.py selftest`. The rehearsal's checkers
  use Symposium through its `/symposium` commands, as the agent does.
- **The skill's Python libraries are in `requirements.txt`**, with their pinned versions in
  `requirements.lock.txt`, at the skill's root: `make test` uses them, and the skill builds its own
  environment from the lock.
- **The hand-off note is the technical report's "Hand-off note" section,** no longer an artifact
  of its own: analyze publishes no `handoff`, and interpret reads the section from the technical
  report.
- **The main report points into the full report in plain words**, "full report, section <number>: <title>", and links
  the full report once, as a whole.
- **A table a later step links to that publishing held as a file is linked by its file,**
  `@<artifact>#<table>_download`, from the `moved` list of the publish result.
- **`check_stages.py` accepts a stage table embedded or held as a file.**
- **RECORD.md states each artifact's type** where it did not: a stage's outputs and `data_<key>`
  are Data, `source_<key>` a ScientificPublication, a user's file a Data import citing its stored
  copy.
- **Every file an artifact cites is its own.** RECORD.md, "Names": each file, figure, code
  bundle and user input file is stored in `files` as Symposium's SIZING.md, "Files", sets out,
  `<artifact name>.<content name>.<extension>`, and cited with the citation and `sha256` the store
  returned for that name; each Analysis's `code_download` is the scripts that stage ran.
  ANALYZE.md's list of what the library holds, REPORT.md's publishing steps and INTERPRET.md's
  figures point to it. Symposium's `publishing publish` refuses a Content citing another
  artifact's or Content's file.
- **Each stage's decision record is held as written.** ANALYZE.md, "What Each Stage Records":
  each Analysis's `procedure` holds its block as the YAML block, with the keys it lists; prose
  around it does not stand in for it. `check_stages.py` names a block no Analysis holds and a key a
  block lacks, read whatever the case, spelling, indentation or code fence; where a stage is
  reused, a block no Analysis of the run holds is not named.
- **The class composition's `significant` is defined where the table is listed:** the features
  meeting the cut-off in "Volcano plot by class", a raw p-value with a fold change, not a q-value.
- **Rehearsal.** answers.md asks interpret only to publish the question, and analyze also to
  store the four input files; it answers interpret's group colours. `compare.py` adds A7, an
  interim check that no two Contents of the run cite the same stored file.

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
