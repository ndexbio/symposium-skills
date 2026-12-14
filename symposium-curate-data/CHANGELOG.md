# Changelog — symposium-curate-data

Versions follow [semver](https://semver.org). The release tag is `symposium-curate-data-v<version>`, and it
is where the version lives: the build stamps it into the zip's name and into the skill's
frontmatter, as `metadata.version`. The repository's
[README](../README.md#building-and-releasing) has the release steps.


## 0.3.0 — 2026-12-02

Needs Symposium Skill 0.4.3, with its `run`, `goal-chooser` (with `graph`) and `publishing`
commands, its goal isolation levels, and `publishing start --size-classes` with
`reference/SIZING.md`.

### Added

- **"Reuse existing data?"**, asked every run right after the community is captured, recorded in
  `run.json` as `reuse`, and one of the skill's stops. No: `curate_data.output` runs at Open Read
  and Bounded Publish, Symposium's goal isolation levels, and every source is published for the
  run's own goal. Yes: the new call site `curate_data.reuse` captures one or more curation goals,
  in any community, a community alone not being a choice; it runs at Open Read, and
  `curate_data.output` at Open Read and Captured Publish. What may be reused is the set
  `goal-chooser graph` gives for it; only a publication is reused, and the run still publishes its
  own passages, tables and Argument for it. The corpus index's "reused" sources, step 7's lookup
  and the closing report's count apply only with reuse.

- **A goal anchors each corpus.** Each run opens a `ResearchGoal` holding the hypothesis, marked
  with `skill`, `mode: curate_data` and `short_name`; every other artifact serves it alone and
  carries the goal short name in its name.
- **The corpus index.** Each run's last artifact names every source of the corpus by address,
  reused sources included, so the goal's graph is exactly the corpus.
- **The corpus index records how each source was reached.** Its `sources` table's `reached_by`
  holds `origin`, or the hop's direction and the origins it came from by address, as the review
  table's Note names the link.
- **`reference/RECORD.md`** fixes what a curation publishes: each artifact's type, role and
  topic, the properties each publication and Argument carries (identifier, kind, licence,
  retraction status, access, clauses), each publication's `download` Content and the copy read, each passages and
  table artifact citing its publication by address, and the corpus index's tables `sources` and
  `coverage`.
- **A known-answer control** for the rehearsal: `rehearsal/known-answer.json`, a hypothesis the
  literature settles, with the sources a curation of it must find.
- **`make test`** runs the skill's offline checks in `tests/test_skill.py`: what `SKILL.md` and
  `reference/` state about the run, the goal chooser's request, the record, the hop and access.
- **What a run publishes is sized.** `reference/size_classes.json` classes each artifact's
  properties under the rules of Symposium's `reference/SIZING.md`, and `publishing start` is
  given it with `--size-classes`. Everything the skill publishes is content a Ground cites, or an
  extracted Argument, so nothing is moved to a file: an artifact over the embedding policy's
  review size is refused when published, to be narrowed to the passages or rows that bear on the
  hypothesis.

### Changed

- **The rehearsal checks structure only** (REHEARSAL.md, "How a run is judged"): each planned
  step finished, its outputs and records exist and are well formed, and the skill's own rules
  hold; never which sources the corpus holds. C11 (the known answer) is removed, with
  `rehearsal/known-answer.json` and `check_run.py --known-answer`; the MMR hypothesis stays, as
  the control hypothesis, run for its structure.
  C9 checks that each `sources` row is an origin or names its hop from an origin, and no longer
  that at least one source came by the hop: the skill allows a corpus with none.
- **The rehearsal's verdict is mechanical, with no interim tier and no analysis agent**: C10 for
  validity, and every check of the planned run decides (C1 to C10 and C12); a row no check wrote
  fails, and a hard stop fails the rehearsal and is named. A failure is traced to its root cause
  outside the rehearsal.
- **RECORD.md says what a run reads while it builds the record**: its input set, the composite
  graph `goal-chooser graph` gives for the goals the user chose at `curate_data.reuse`, where it reuses, and its own goal's
  artifacts in its run folder; of a record copy, only the files the graph names, never the
  folder listed or searched, an example's form included.
- **Rehearsal:** the relay answers in `answers.md`'s own words, with the run's facts filled in and
  the conversation so far, checked in code and logged as RELAY DRIFT where it strays; approval is
  read from the answer's words in code; the relay and the analysis agent run with project settings
  only and no MCP server; the verdict is
  decided by tier (validity C10; final result C11, C8; the rest interim).

- **`run.json`'s `reuse` is exactly `"none"` or `"goals"`** (SKILL.md); the communities and goals
  `curate_data.reuse` captured stay in its response file.
- **The rehearsal judges what a run produced, not how it was worded or run.** C12 takes whether
  `goal-chooser graph` ran from the record it leaves in the run's folder, not from command text,
  reads `reuse` as the string SKILL.md fixes, and reads a Ground's citation without the
  passage it quotes, so an `@` in quoted text is not taken for a citation; C6 and C7 check each artifact's current version;
  C11 matches an anchor by its DOI or its PubMed ID (the known answer carries both), and
  identifiers are read in any written form, a Markdown link included; an index whose `sources`
  file cannot be fetched is noted, not failed; the relay names every community it chooses, and
  its yes-or-no answers are read by their meaning.

- **A goal's `text` is the hypothesis word for word and nothing else.** What Symposium's
  `ResearchGoal` and the principal's charter ask a goal to state, its scope, what would count as
  success and that a bounded negative is a complete result, goes in its `description`.
- **A run's isolation is the call sites' levels.** "A run reads only its own community" and
  "before a community is captured, read nothing in it" give way to the levels each call site
  states; step 7 syncs and, on resuming, reads only the run's own goal's artifacts.
- **The skill's tests, in `tests/test_skill.py`, read only the skill's own files; the rehearsal's
  checker uses Symposium through its `/symposium` commands** (`goal-chooser response`, `graph`),
  the command named by `SYMPOSIUM`.
- **The review table is `CURATING.md`'s.** `SKILL.md` names `CURATING.md` wherever it names the
  review table, and step 6 reads it in full before the table is drawn; step 5 ends only when every
  source carries the status and note `ACCESS.md` gives it. `ACCESS.md` links the review display by
  its own heading.
- **The user's own OpenAlex API key is used where it is saved.** "Before you start" checks for
  `~/.config/openalex/api_key` without reading it out, and where it is absent says where a free key
  comes from; `SEARCHING.md`, "An OpenAlex API key", passes it on every OpenAlex request, read from
  the file inside the command and never written anywhere, and says what to do once OpenAlex's
  shared keyless budget is spent. Where no index of open copies answers, nothing stands in for the
  lookup, and the review table says `Open-copy lookup not run: <why>` (`ACCESS.md`, `CURATING.md`).
- **The rehearsal runs from one unattended script, judged at the skill's milestones.**
  `rehearsal/driver/rehearse.sh [--run bile|mmr]` deletes every earlier rehearsal's run folders,
  then runs one run to its end: `mmr`, the known-answer control, by default, or `bile`, the
  rehearsal hypothesis, a new goal in the reserved community `rh_curate_data` on the local data server, founded by the preflight the
  first time and found after, the goal's short name carrying the rehearsal's name and given in the
  first prompt; one rehearsal of curate-data or evaluate-hypothesis runs at a time, under a lock;
  the answers decline reuse, and C12 checks that every artifact cites only the run's own goal, the
  run's artifacts being those its goal's graph owns; it prints each prompt it sends; each stop is relayed from `answers.md` by `answer.py`, a question
  it does not list marked `UNLISTED`. Only four hard stops end it early (`rehearsal/watch.py`): the session's
  memory, the spend ceiling, a write Symposium reports in a community other than the step's own,
  and a session hung: no work and no background notice for 30 minutes while not waiting on a
  background shell command, decided from Claude Code's event stream (2.1.288 or later), the only
  agent the rehearsal supports; a turn whose result is written, with nothing but a gate running and
  no wake-up pending, is done, and a session that has not exited 60 seconds later is stopped with
  what it left running, the gate recognised by Symposium's standard `gate --watch` as the last
  segment of its command. Claude Code waits for a turn's background work after its reply up to `BACKGROUND_WAIT_CEILING_MS` (30 minutes by default, 10 to 60 allowed, refused by preflight otherwise), passed to it with `--settings`. When each step ends, `check_run.py` judges what the
  run produced, by meaning, at the skill's milestones; the summary lists every check, PASS, FAIL or
  NOT REACHED, gives one verdict, and on FAIL an agent's root cause and focused fix for each
  failure.
  The QA folder is installed with `make deploy-local`.
- **Step 4 reads `TRAVERSING.md` in full before the first citation call**, as step 6 reads
  `CURATING.md` before the review table; the line under step 4's link says what the hop is for,
  and `TRAVERSING.md`, "Running the hop", says how it is read.
- **The hop is read from a citation index, and a publisher's notice is respected.** "Running the
  hop" in `reference/TRAVERSING.md` reads each origin's references and citers from a citation index,
  and every review-table row beyond the origins names the link that reached it; a mirror's copy
  carrying the publisher's notice that it may not be downloaded leaves its source at abstract
  (`reference/ACCESS.md`). The known-answer control checks Taylor et al. 2002, whose publisher
  restricts machine download, at `citation_only`.
- **A finished run is marked `closed`.** Once the closing report is given, `run.json`'s `status`
  is set to `closed`, then `/symposium run finish` marks the run finished.

- **The Symposium skill's version is checked.** "Before you start" declares the minimum Symposium
  skill version, `0.4.2`, and runs `/symposium --help --check-min-version` with it; a mismatch is
  passed to the user as a warning, and the run goes on.

- **A run reads only its own community**, never another community's record: `SKILL.md` says so,
  and the rehearsal stops a run that writes in another community.

- **Runs are kept as Symposium keeps runs**, with `/symposium run start`, in
  `~/.symposium-curate-data/runs/<short name>_<created>/`.
- **The community is chosen with Symposium's goal chooser**, at the call site
  `curate_data.output`; a new community is founded with an admin who runs the gate and a member
  who publishes.
- **Publishing goes through Symposium's `publishing` commands**: the short name and the gate are
  checked before searching, the goal goes first, and every submission names its member.
- **Symposium is found by invoking `/symposium --help`.**
- **Steps 3 to 6 are each done by their document**, read in full when the step starts, and the
  review table has a fixed header row and a **Coverage** synopsis (`reference/CURATING.md`).
- **Access starts from an index of open copies** (OpenAlex's open-access fields, or Unpaywall):
  each copy it lists counts at its rung, and a mirror's server error sends the source to the other
  mirror (`reference/ACCESS.md`).

- **The README stays in the repository.** The zip holds what the agent reads: `SKILL.md`,
  `reference/` and the licence. The README is documentation for people, read here before
  installing.
- **The rehearsal reads the corpus index's tables embedded or as a file**, and notes each of the
  run's artifacts over EMBED_REVIEW without failing on it.

## 0.2.0 — 2026-11-13

Needs Symposium Skill 0.3.0, which lets a command name the member it runs as.

- **Each run has its own folder** under the user's home directory, named for its community and
  a short name drawn from the hypothesis. Runs work from any directory, several go at once on
  one machine, and a new agent session lists the runs in flight to resume.
- **Every command names the member it runs as**, taken from Symposium's listing, so a run works
  beside other runs and other Symposium work.
- **A gate watches for the whole of publishing**, started by the run under a user context that
  holds the `gate` grant.
- **Sources publish side by side** through sub-agents, each source in order within itself.
- **A readable copy is a retrieved source**: publisher HTML and a PDF with a text layer are
  quoted from, with rules for rendering them.
- **Selection follows the hypothesis**: every result that bears on a clause is taken, the
  contrary ones included, with the conditions it holds under.
- **The review shows how much of the corpus carries content**, in all and by clause.
- **The release zip is `symposium-curate-data_skill-<version>.zip`** and holds one folder in the
  Agent Skills format, with this skill's README and licence inside it. The skill's frontmatter
  holds the Agent Skills fields: `license`, and its version under `metadata`.

[Install Skill Instructions](../README.md#installing-skill)

## 0.1.0 — 2026-11-11

The first release. A prose skill: one hypothesis in, a grounded corpus in a Symposium community
record out.

- **Reads a hypothesis** stated `If [Cause], then [Effect], because [Rationale]` into facets —
  entities, methods, populations, outcomes — and puts them to the user before searching anything.
- **Searches** six literature indexes and five data repositories in four query families built from
  the three clauses, one of which looks deliberately for work that contradicts the hypothesis.
- **Expands one citation hop** from the strongest results — backward into references, forward into
  citing works, sideways through co-citation — bounded by the score the starting points set.
- **Settles access** down a six-rung ladder from the publisher's open text through PMC mirrors,
  preprints, author deposits and deposited data to the abstract, triaging what each host returns
  and reaching sources the way a reader without a subscription does.
- **Curates and reviews**: identity, retraction status, independence and coverage, then a table
  the user works row by row — reject, retry, keep as a citation, add a source the search missed,
  or start over — until they approve it. Nothing reaches the record before they do.
- **Hands the corpus to the Symposium skill**, which owns the data model, the extraction SOP, the
  importer role and the gate, and publishes each source as a `ScientificPublication` with the
  passages, tables and Argument that ground on it.
- **Reaches Symposium by describing the work**, in the record's own vocabulary — a session, a
  community, a Member publishing artifacts in the `importer` publishing role — so that Symposium's
  own documents decide what needs reading. The skill names no file inside Symposium and no
  layout it does not own, and a lint rule holds that line.
- **Draws a line at what may be taken** from a source: measurements are rendered as recorded,
  sentences are bounded attributed quotation, and everything derived is written fresh.

Requires the [Symposium skill](https://github.com/ndexbio/symposium/releases) installed alongside
it.
