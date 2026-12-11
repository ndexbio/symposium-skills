# symposium-curate-data

An agent skill that takes one scientific hypothesis and builds a grounded corpus for it in a
[Symposium](https://github.com/ndexbio/symposium) community record.

Give it a hypothesis stated `If [Cause], then [Effect], because [Rationale]`. It searches the
literature and the data repositories for the works that bear on it, expands one citation hop,
works out what it can actually retrieve, shows you the result, and — once you approve — publishes
each source as a `ScientificPublication` with the passages, tables and Argument that ground on it.

## What you need

**The Symposium skill**, installed alongside this one, from
[its releases](https://github.com/ndexbio/symposium/releases). Everything this skill produces
reaches a record through Symposium: the session, the community membership, the validation, the
publishing and the gate. Symposium will also take you through standing up a data server and
founding a community if you have not got one.

**An OpenAlex API key, optional**, saved alone in `~/.config/openalex/api_key`. OpenAlex answers
requests without a key from one small free daily budget shared by everything on your network; your
own free key, from [openalex.org/settings/api](https://openalex.org/settings/api), has a budget of
its own. The skill reads the file inside each OpenAlex request and never shows the key. Without it
the skill still runs; where the shared budget runs out, it says so and searches the other indexes.

**A community to publish to**: one you are a member of, joined on this machine, or a new one the
skill founds with you through Symposium — an admin who runs the gate and a member who publishes.
You choose it with Symposium's goal chooser at the start of the run.

## Installing Skill

[Installing Skill](https://github.com/ndexbio/symposium-skills/blob/main/README.md#installing-skill) has
the steps: how to install skill in agent.

The Symposium skill this one needs installs the same way:
[Installing Skill](https://github.com/ndexbio/symposium/blob/main/README.md#installing-skill).

This README is read here, in the repository; the zip holds what the agent reads.

## What a run looks like

Say what you want — a hypothesis, and that you want a corpus for it in Symposium.

1. **It reads the hypothesis** into facets: the entities, methods, populations and outcomes that
   become the run's search vocabulary. You see them before anything is searched.
2. **It asks for the scale.** Two numbers — how many works to keep as starting points, and how
   many the finished corpus should hold. Defaults are 10 and 40.
3. **It searches**, in four query families built from the three clauses, including a deliberate
   search for work that contradicts the hypothesis.
4. **It expands one hop** from those starting points — backward into references, forward into
   citations, sideways through co-citation.
5. **It works out access** for each source, descending from the publisher's open text through
   mirrors, preprints, author deposits and deposited data.
6. **It shows you the corpus** as a table, one row per source, with what it could retrieve and
   what it could not. You work the table until you are happy: reject rows, retry them, keep closed
   ones as citations, add sources it missed, or start over.
7. **It hands the corpus to Symposium**, which publishes it: a goal holding the hypothesis, every
   source serving that goal, and a corpus index naming every source. The goal is how a later
   evaluation finds the corpus.

## The four places it stops

**The community**, chosen with Symposium's goal chooser; **"Reuse existing data?"**, and with
yes, the curations to reuse from; and **the scale**, all before anything is searched. **The table**, before anything is published. Nothing reaches the record until you
approve that table.

## What it asks of you

**A hypothesis with all three clauses.** The rationale is the one people leave out, and it is what
a third of the search looks for.

**Attention at the table.** It is the only review gate, and the record is append-only — what gets
published cannot be withdrawn.

**A look at the content line.** Under the review table it says how many sources will enter the
record with something readable, in all and for each clause. A corpus is only as useful as that
number: a source kept as a citation can be cited and carries no evidence.

**Time for the publishing.** Each source becomes several artifacts, published in order within
the source, with a gate watching throughout and sources going side by side where the agent has
sub-agents. Forty sources is a long stretch, and it is meant to be taken in sittings: the run
records what it has published and resumes where it stopped.

## Where a run keeps its state

Each run is kept as the Symposium skill keeps runs: a folder of its own,
**`~/.symposium-curate-data/runs/<short name>_<created>/`**, its short name drawn from the
hypothesis. Its working file, `run.json`, holds the hypothesis, every source, and what has been
decided and published so far; `publishing.json`, written by Symposium, holds where the run
publishes and how far publishing has got.

- **Runs belong to the machine, and work from any directory.** Start the agent wherever you
  like.
- **Several runs go at once.** Each agent session works one run, and a run is worked by one agent
  session at a time; Symposium keeps track of which.
- **Resuming.** Asking to carry on a curation takes up its run where it stopped.
- **It holds names, and no keys.** Communities and handles are in it; credentials stay with
  Symposium.
- **Deleting a run's folder forgets the run.** What the run published stays in the record.

## Working in parallel

Several agents can curate on one machine at the same time, and one agent publishes several
sources at once through its sub-agents. Every submission goes through Symposium's publishing
commands, naming the member who publishes it, and Symposium keeps one goal and one gate for the
run.

## Where it draws a line

It reaches sources the way any reader without a subscription does — the open copy, a mirror, the
preprint, an author's deposit, the data, or the abstract — and it leaves a host alone when the
host has asked automated clients to stay away. Credentials, institutional proxies and ways around
a paywall are outside what it does.

Where you have lawful access to something it could not reach, the table tells you which sources
those are, and you can add a copy you obtained yourself. It records that provenance on the
artifact.

## Authors

Original author: UC San Diego Trey Ideker Lab. Contributing author: Shawn Reuland.

---

Releases and what each changed:
[the changelog](https://github.com/ndexbio/symposium-skills/blob/main/symposium-curate-data/CHANGELOG.md).
Building and releasing this skill:
[the repository](https://github.com/ndexbio/symposium-skills#development).
