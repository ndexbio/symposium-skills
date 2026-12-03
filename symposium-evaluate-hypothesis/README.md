# symposium-evaluate-hypothesis

An agent skill that evaluates one scientific hypothesis against a curated corpus and publishes the
evaluation into a [Symposium](https://github.com/ndexbio/symposium) community record.

Give it a hypothesis stated `If [Cause], then [Effect], because [Rationale]`, the research goals
whose work is the corpus for it, and a community to evaluate in. A team of six members breaks the
hypothesis into testable claims, fixes how they will be judged, reads the corpus against them,
argues each claim, challenges those arguments, and reaches a verdict. It ends with a report in a
fixed format, the same for every hypothesis.

## What you need

**The Symposium skill**, installed alongside this one, from
[its releases](https://github.com/ndexbio/symposium/releases). Everything this skill reads and
publishes goes through Symposium: the runs, the goal chooser, the validation, the publishing and
the gate. It needs a release with the `run`, `goal-chooser` and `publishing` commands.

**A corpus**: one or more research goals, in communities this machine can read, whose work bears on
the hypothesis. The
[`symposium-curate-data`](https://github.com/ndexbio/symposium-skills/tree/main/symposium-curate-data)
skill builds one from a hypothesis, and its goals are the default; goals of any skill will do.

**Somewhere to evaluate**: a community you administer, or a data server you can found one on.
Symposium will take you through standing up a local data server if you have not got one.

## Installing Skill

[Installing Skill](https://github.com/ndexbio/symposium-skills/blob/main/README.md#installing-skill) has
the steps: how to install skill in agent.

The Symposium skill this one needs installs the same way:
[Installing Skill](https://github.com/ndexbio/symposium/blob/main/README.md#installing-skill).

This README is read here, in the repository; the zip holds what the agent reads.

## What a run looks like

Say what you want — a hypothesis, where its corpus is, and that you want it evaluated in Symposium.

1. **It takes three inputs**: the hypothesis; the research goals that are the corpus, chosen
   from the communities this machine reads; and the community to evaluate in, an existing one or
   founded new.
2. **It shows you the team** — Lead, Methodologist, Librarian, Analyst, Skeptic, Adjudicator — and
   the handle each will publish as. You approve or change it, and it invites the members.
3. **It frames the evaluation** as a goal in the record.
4. **It breaks the hypothesis into claims**, names the rival explanations, and fixes the scales
   and the rule it will judge by. You see all of it before any evidence is read.
5. **It reads the corpus** against every claim, in parallel where it can, and appraises what it
   finds.
6. **It judges each claim** in an Argument grounded on the corpus sources.
7. **It judges each claim a second time, unseen**, and publishes a challenge wherever the second
   judgment differs from the first.
8. **It reaches a verdict** — stands, weakened or refuted — with how certain, what the outcome
   rests on, and how much of the hypothesis the corpus could test. Claim by claim, the record
   shows whose reading was adopted.
9. **It says what would settle the open points**, or why nothing would.
10. **It writes the report**, publishes it, and shows it to you in full. It saves what it showed
    as a Markdown file and ends with that file's full path.

## The places it stops

**A similar evaluation**, only where the community you choose already holds one of the same
hypothesis: build on it, start a new run under a short name of its own, or stop. **The team**,
before anyone is invited. **The claims and criteria**, before evidence is read. **Corpus
coverage**, only where no source in the corpus runs the test that a claim the hypothesis depends
on needs. Each stop offers its choices as a list.

## What it asks of you

**A hypothesis with all three clauses.** The rationale is what the mechanism claims are drawn
from.

**Attention at the claims.** How a hypothesis is split into claims decides what the evaluation
can find, and the record is append-only.

**A corpus gathered for this hypothesis.** The evaluation says what that body of evidence
supports. Where the corpus cannot reach a claim, the report says so.

## Where a run keeps its state

Each run is kept as the Symposium skill keeps runs: a folder of its own,
**`~/.symposium-evaluate-hypothesis/runs/<short name>_<created>/`**, its short name drawn from the
hypothesis. Its working file, `run.json`, holds the hypothesis, the corpus goals, the team, and
what has been decided and published so far; `publishing.json`, written by Symposium, holds where
the run publishes and how far publishing has got. Drafts and the corpus index sit beside them.

**The report file** is in that folder too, once the run has finished:
`<short name>_eval_<date and time>_<eval community>.md`. It holds the published report and the
rest of its entry in the record, as Markdown, and it is yours to copy wherever you want it. A run
is kept 14 days unfinished and 21 days finished.

- **Runs belong to the machine, and work from any directory.** Start the agent wherever you
  like.
- **Several runs go at once.** Each agent session works one run, and a run is worked by one agent
  session at a time; Symposium keeps track of which.
- **Resuming.** Asking to carry on an evaluation takes up its run where it stopped.
- **It holds names, and no keys.** Communities and handles are in it; credentials stay with
  Symposium.
- **Deleting a run's folder forgets the run.** What the run published stays in the record.

## Working in parallel

One agent works as the whole team at once: its sub-agents publish as different members side by
side, every submission going through Symposium's publishing commands and naming the member who
publishes it, and Symposium keeps one goal and one gate for the run. Several agents can also
evaluate on one machine at the same time without disturbing each other.

## What it reads, and where it publishes

It reads the corpus goals' graphs, through the copies of their communities' records Symposium
keeps on your machine, and publishes into the eval community. The corpus is the whole of its
evidence. Each source it relies
on is copied into the eval community exactly as the corpus holds it, with a link back, so every
quotation in the evaluation can be checked there.

## Authors

Original author: UC San Diego Trey Ideker Lab. Contributing author: Shawn Reuland.

---

Releases and what each changed:
[the changelog](https://github.com/ndexbio/symposium-skills/blob/main/symposium-evaluate-hypothesis/CHANGELOG.md).
Building and releasing this skill:
[the repository](https://github.com/ndexbio/symposium-skills#development).
