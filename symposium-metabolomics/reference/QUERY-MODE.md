# Query: answering from what this skill has published

A query is a question about work this skill has already published: what analyses found or hold,
what interpretations concluded, or both together, across any number of communities. For example:
*"Given the analysis `ibd_surgery_metabolome` in `ibd_library` and the interpretation in
`ibd_surgery`, how strong is the evidence that bile acids change after colectomy?"*

A query answers from the record, by reasoning over the data it finds there and nothing else. It
never runs analyze or interpret, and publishes nothing — no artifact, no file, no Message. Its run
holds its goal-chooser files. What all modes share is in [SKILL.md](../SKILL.md).

## 1. Say what is starting

Your first text is one line, from the request alone: `Starting query:`, then the question in
brief and the sources it will read where they are known ([SKILL.md](../SKILL.md)). Write it
before any tool call; where one has already come first, write it before the next. Then start the query's run, as [SKILL.md](../SKILL.md), "The run, and
its working file", sets out.

## 2. Gather the sources

A query reads a set of **sources**. A source is one community, one kind of data — analysis or
interpretation — and, optionally, the goals named in it. A query has zero or more analysis
sources and zero or more interpretation sources, and at least one source in all; one community
can be a source of both kinds.

- **For each kind the question refers to**, capture its sources at the call site
  `query.analyses` or `query.interpretations` ([SKILL.md](../SKILL.md), "Finding this skill's work
  in a community"), with `user_provided` holding the communities and goals the question names (a
  run it names by short name or task is the goal carrying that `short_name` or `task`).
- **Only the kinds the question refers to are captured.** At least one source is needed in all.
- **Where the answer turns on one goal** (a number, a direction, a verdict) and a source lists
  several, ask which, with the list.

Before reading, state the sources back in one table: community, kind, and the goals, or "every
goal of that kind". The answer gives that table again, as a table, straight after its answer in
plain words. A follow-up question in the same session keeps them unless the user changes
them.

## 3. Read only those sources

For each source, have Symposium give the graph of its goals (every goal of that kind in the
community, where none is named), as [SKILL.md](../SKILL.md), "Finding this skill's work in a
community", sets out. Read the artifacts in those graphs: their properties, each Analysis's
`procedure`, the tables they embed, the findings, conjectures and reports. An interpretation's
graph includes the analysis tables it cites; a question about interpretations alone may draw on
them, labelled as cited. A table held as a file is fetched into a temporary folder under
`<user home>/.symposium-metabolomics/` and removed when the answer is given. How a cited artifact
was made is asked of Symposium for that artifact alone, when the question turns on it.

Read nothing else in any community, whatever its name or title suggests.

## 4. Answer

- **The answer first**, in plain words, then the evidence it rests on, then its limits.
- **Every fact names its source**: the artifact by address, and the community and goal it
  belongs to.
- **What the record states, and what you work out from it, are kept apart.** A count, a median
  or a comparison computed now from a published table is labelled as computed now, from which
  table, by what calculation. It is not a result the record holds.
- **A finding is reported as it was published**: its tier, its tag (observed, inferred,
  speculative), its verdict and its limits. A conjecture is said to be one.
- **Where sources differ** — two interpretations that disagree, an interpretation that corrects
  an analysis's wording, a later report that supersedes an earlier one — give each, and say which
  stands and why.
- **General knowledge is labelled as general knowledge**, never presented as what the record
  holds. A source outside the record is not searched for unless the user asks, and is then
  labelled as outside the record.
- **Where the record cannot answer**, say so, and say what would: a new analysis (analyze) or a
  new interpretation (interpret). Offer it; do not start it.

A query ends with its answer. It produces no report and no report file.
