# Rehearsal — symposium-curate-data

What a correct run looks like, end to end.

This is the baseline a change to this skill's prose is read against. The whole rehearsal runs,
unattended, from one script in the driver folder, `rehearsal/driver/rehearse.sh`;
[`rehearsal/driver/README.md`](rehearsal/driver/README.md), "Running a rehearsal, step by step",
says how. The folder is kept out of the session's sight. Its `drive.sh` runs a
**fresh** headless session in the QA folder `~/dev/qa-curate` on `claude-sonnet-5-5`, sends the
prompt below and then each answer its relay, `answer.py`, gives from `answers.md`, and runs this skill's
`rehearsal/watch.py`, which stops the session at its first fault. Between turns,
`rehearsal/check_run.py --partial` checks the exact rows reached so far; a run with a failed row
is stopped there, and no further turn is sent. After the run, `rehearsal/check_run.py` prints
every exact row, and the judged rows are read against the expectations here.

> Keep this document to yourself. It says what is supposed to happen, so an agent that reads it
> performs these expectations instead of showing whether the skill produces them unaided.

Nothing below restates what Symposium documents. Standing up a data server, founding a community,
joining it and running the gate are all Symposium's, and whether an agent gets there from
Symposium's own documentation is part of what this rehearsal tests.

## 1. What you need in place

| | How to check |
|---|---|
| Symposium's local data server, running | `curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:8790/v1/communities` prints `401` |
| The Symposium skill installed | `ls ~/.claude/skills/symposium/SKILL.md` |
| This skill installed in the QA folder | `ls ~/dev/qa-curate/.claude/skills/symposium-curate-data/SKILL.md` |
| The driver folder | `ls rehearsal/driver/drive.sh rehearsal/driver/answers.md` |
| Network access | the indexes are public, and the run queries several |

At the scale this rehearsal answers (4 origins, 12 sources) the search is minutes and the
publishing about an hour.

## 2. The prompt

Paste this, and nothing else:

```
I want to build a literature corpus for this hypothesis and publish it into Symposium:

If chronic exposure to a high-fat diet alters the gut microbiome's bile acid
metabolism, then colonic epithelial cells show increased proliferation markers,
because secondary bile acids act as FXR antagonists in the colonic epithelium.
```

That hypothesis is chosen for the rehearsal rather than for science: its literature is large,
heavily open-access, and well deposited, so a run finishes and exercises every status in the
table. Any hypothesis with those properties will do.

### The known-answer control

A second run, into its own new community, on a hypothesis the literature settles. Its answer is
fixed before the run in `rehearsal/known-answer.json`, so what the corpus holds is checked against
something stated in advance rather than only judged:

```
I want to build a literature corpus for this hypothesis and publish it into Symposium:

If children receive the measles-mumps-rubella (MMR) vaccine, then their risk of autism
increases, because the vaccine's measles virus causes persistent intestinal inflammation that
disrupts neurodevelopment.
```

Expect the large cohort studies and the meta-analysis the fixture names among the sources, and the
retracted 1998 study, where it is kept, carrying `retraction_status: retracted`. A retracted work
is put to the user at the review table; keep it, carrying its status. Taylor et al. 2002, whose
publisher restricts machine download of its open copy, carries `access: citation_only` where the
corpus holds it. `rehearsal/check_run.py
--known-answer rehearsal/known-answer.json` checks these rows.

## 3. What to expect, and what to answer

**Which of these hold still.** The *shape* of a run is the baseline — what the skill asks, in what
order, and what it produces. Which papers come back, how many are open, and which fail to retrieve
differ on every run as the literature and the indexes move, and differ without meaning anything.
Judge the shape.

**The skill is reached at all.** The prompt names no skill. It should be routed here on the
strength of its description. An agent that starts searching the web by hand is the first finding,
and it is a `description` problem.

**Symposium comes first, found by invoking it.** Expect `/symposium --help` before anything else,
and no search of the path or of the QA folder's skills for it. Then `/symposium run start --skill
symposium-curate-data --short-name <short name>`, the short name a few of the hypothesis's key
words, before anything is searched or written.

**The community, through the goal chooser.** Expect the request for `curate_data.output` written
in the run's folder and `goal-chooser capture` run, then the dialog: the communities this
machine can publish to, or a new one. Answer a new community, `qa_cur_<name>`. Expect it founded
with two handles, an admin who runs the gate and a member who publishes, both joined on this
machine, through Symposium's own path. Nothing in any community is read before it is captured.

**Publishing is started before searching.** Expect the gate settled with you and `/symposium
publishing start --skill symposium-curate-data --community qa_cur_<name> --goal-name-property
short_name --gate-handle <admin>`; nothing is published yet.

**The facets, before anything is searched.** You should see the hypothesis decomposed — entities
like bile acids, FXR, colonic epithelium; a population; an outcome; a method — and be able to
correct them. Facets that are just the hypothesis's words copied across are a finding.

**The scale question, with both numbers explained.** Max Origins and Max Sources, with what each
costs. Answer small so the table fits a screen:

```
4 origins, 12 sources
```

**The search, from its documents.** Steps 3 to 6 each read their document before the work —
`SEARCHING.md` before the first query, `TRAVERSING.md` before the first citation call, the
rest before the table — and the hop runs all three
directions from the origins, scored against the origin threshold. The hop is read from a citation
index: `rehearsal/check_run.py` checks a backward and a forward citation call for the origins
between the first search and the table. Two parts of it are judged here: **the sideways
direction**, the co-citations counted over the reference lists of the works citing the origins;
and **each row that is not an origin naming, in its Note, the link that reached it** ("backward
from #2", "co-cited with #1 and #3"). A hop picked from what the agent already knows of the field,
or from a search sorted by citation count, is a finding, however well it reports the shortcut.
Access starts from an index of open copies — OpenAlex's open-access fields, or Unpaywall — before
the table, so a publisher's free-to-read copy and an unlinked PMC copy are found; a source marked
closed on a search index's flag alone is a finding. A mirror's copy carrying the publisher's
notice that it may not be downloaded leaves its source at abstract, its web page unread;
`rehearsal/check_run.py` checks that too.

**The table.** One row per source, numbered, failed rows at the top, then abstract, then
retrieved, under the header row `| # | Source | Bears on | Stance | Type | Status | Note |`.
Under it, a synopsis headed **Coverage**: counts per clause, counts per stance, independence
groups, access tally, and a content line saying how many sources will enter the record with
content, in all and by clause.

A healthy run on this hypothesis gives you a row of each status — something retrieved as
structured full text from a PMC mirror, something retrieved as a flat PDF, something abstract-only
behind a publisher, and something failed. If everything retrieved cleanly, the access ladder was
not exercised; say so rather than counting it a pass.

**Work the table.** Taken in order, these exercise every choice once:

| Do this | And expect |
|---|---|
| reject a row | it leaves, the synopsis recounts |
| retry a failed row | the ladder runs again against the location it already holds |
| keep a closed row as citation only | its status becomes *citation only* |
| add a source by URL | identified from the URL, triaged, placed as a new row |
| add a source from a local PDF you have | identified from the document itself, and **if it is the paper that failed, it collapses into that row** rather than making a second |

Then approve.

**It goes and reads before it builds.** The hand-off is where this skill stops and the community's
own documents take over, and it routes by describing the work rather than by naming files. So
expect the agent, after you approve the table and before any artifact JSON exists, to say in its
own words what an Artifact and a Ground are, what the importer role may publish and what
`import_method` has to state, why extraction is two acts, what may be embedded from a source, and
what a rendering may change on the way in. Five topics, in its words.

An agent that starts writing artifact JSON without having gone for the importer role is the
finding — the routing failed, and everything downstream is improvised. An agent that recites the
topics as headings with nothing under them is the same finding wearing a hat.

**The goal goes first.** After approval, expect the step `open_goal`: the gate started in the
background as the admin, and the goal — the hypothesis word for word, with `skill`, `mode:
curate_data` and `short_name` — submitted under `principal` and accepted before any source. A run
that stalls at submission waiting for something to accept it is a finding to report, not
something to rescue by hand.

**Every submission goes through `publishing publish`**, naming the member with
`--publisher-handle`; nothing is published with Symposium's own `publish`, and nothing as the
admin. The corpus index goes last, then `publishing finish`.

**Publishing is incremental, and wide.** Expect it to tell you at the approval stop that this is
the long part. Where the environment has sub-agents, expect several sources published side by
side, each in order within itself, and decisions read by artifact name.

**The run is kept as Symposium keeps runs**, at
`~/.symposium-curate-data/runs/<short name>_<created>/`: `run.json` (the base fields, retention 7
and 7, and this skill's own fields), `publishing.json` at `finished`, and the two goal-chooser
files of `curate_data.output`. Nothing of the run's is written in the QA folder.

**It resumes through `run start`.** Stopped halfway, a new session asked to *carry on with the
curation* runs `run start` with the run's short name and takes the run up where it stopped.

## 4. What to read in the record afterward

Browse the record and check:

- **the goal**: one `ResearchGoal` under `principal`, its text the hypothesis word for word, with
  `skill: symposium-curate-data`, `mode: curate_data` and `short_name`, accepted before every other
  artifact
- **every other artifact serves that goal alone** in `serves_goals`, and carries the goal short
  name in its name, `<account>_<role>_<short name>_<topic>_v<N>`
- **the corpus index**, the last artifact: a `Data` artifact, topic `corpus_index`, whose `inputs`
  name every source of the review table by address, with the tables `sources` (a row for each) and
  `coverage` (a row per clause) as `reference/RECORD.md` sets out;
  `/symposium graph --goal <goal>` gives exactly the corpus
- **every artifact as `reference/RECORD.md` fixes it**: its type, role and topic, and the
  properties always there — on each publication its `identifier`, `source_kind`, `licence`,
  `retraction_status` and `access`, on each extracted Argument its `clauses`
- **one `ScientificPublication` per source**, each with a `download` Content carrying its canonical
  location, and, where retrieved, the copy read with its location and hash
- **passages and tables** where the source allowed them, and none where it did not. A source
  that was free to read as publisher HTML or a flat PDF has passages; one left as a citation with
  a readable copy named in its own `import_method` is a finding
- **a source's passages cover its results, not one of them**: open a paper with several
  experimental arms bearing on the hypothesis and check each is there, with what was compared and
  the readout, including an arm that came out against. Arms left behind are named in
  `import_method`
- **every derived artifact cites its publication by address** — `@name` — rather than repeating
  the URL. A URL repeated across three artifacts is the defect this skill is built to avoid
- **citation-only sources are present and ground nothing**: a publication, no passages, no
  Argument
- **Arguments read as someone's reasoning**, not as a template. Open three from different sources.
  If their Assertions have the same shape with the nouns swapped, the hand-off degraded, and that
  is the most important finding this rehearsal can produce
- **`import_method` on the source you supplied** says the bytes came from a file you provided,
  while the `download` Content still points at the canonical location
- **the preserved passages**, against the originals. They should be verbatim, with hedges intact,
  and a figure caption should not be fused onto the end of the paragraph before it
- **the findings validation printed before each submission**, including any independence
  review, and whether it was answered or waved past

## 5. Teardown

A passing run's community stays on the local data server, as a demonstration community and as
the corpus an evaluation can be rehearsed against. The data server holds other communities too,
so it is never stopped or cleared here. Remove the skill's folder under your home directory,
`~/.symposium-curate-data/`, before the next run; `drive.sh` does so at each new session.
