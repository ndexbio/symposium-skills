# Query: answering from what this skill has published

A query is a question about work this skill has already published: what an analysis in a
library community found or holds, what an interpretation in an interpretation community
concluded, or both together. For example: *"Given the analysis `ibd_surgery_metabolome` in
`ibd_library` and the interpretation in `ibd_surgery`, how strong is the evidence that bile acids
change after colectomy?"*

A query answers from the record, by reasoning over the data it finds there and nothing else. It
never runs analyze or interpret, keeps no run and no working file, and publishes nothing — no
artifact, no file, no Message.

## 1. Say what is starting

The first thing written once this skill has loaded is one line: answering from the record, the
question in brief, and the communities it will read where they are known.

## 2. Find the data the question refers to

Decide which data the question refers to: analysis data, interpretation data, or both. For each,
find it as [SKILL.md](../SKILL.md), "Finding this skill's work in a community", sets out:

| Data | Community | Goals listed | Narrowed to |
|---|---|---|---|
| analysis | the library community the user names or chooses | `mode` `analyze` | the analysis the user names, if any |
| interpretation | the interpretation community the user names or chooses | `mode` `interpret` | the interpretation the user names, if any |

- **A run the question names** — by short name, task or goal — is that goal. Where the name
  matches none of the goals listed, say so and show the list.
- **Where the question names no run**, the data is every listed goal's graph. Where the answer
  turns on one analysis or one interpretation (a number, a direction, a verdict) and several are
  listed, ask which, with the list.
- **Where the question names no community**, ask for it as that section's step 1 says. Ask once
  per kind of data; a follow-up question in the same session keeps the communities and goals
  already chosen.
- **None listed:** say the community holds no analysis or no interpretation by this skill, and
  ask for another community.

## 3. Read only that data

Read the artifacts in the chosen graphs: their properties, each Analysis's `procedure`, the
tables they embed, the findings, conjectures and reports. A table held as a file is fetched into
a temporary folder under `<user home>/.symposium-metabolomics/` and removed when the answer is
given. A pointer is followed only to the table it names — by address in the same community, by
location in the library — which is in the graph of the analysis its interpretation names.

Read nothing else in either community, whatever its name or title suggests.

## 4. Answer

- **The answer first**, in plain words, then the evidence it rests on, then its limits.
- **Every fact names its source**: the artifact by address, and the community and goal it
  belongs to.
- **What the record states, and what you work out from it, are kept apart.** A count, a median
  or a comparison computed now from a published table is labelled as computed now, from which
  table, by what calculation. It is not a result the record holds.
- **A finding is reported as it was published**: its tier, its tag (observed, inferred,
  speculative), its verdict and its limits. A conjecture is said to be one.
- **Where analysis and interpretation differ** — an interpretation that corrects the analysis's
  wording, a later report that supersedes an earlier one — give both, and say which stands and
  why.
- **General knowledge is labelled as general knowledge**, never presented as what the record
  holds. A source outside the record is not searched for unless the user asks, and is then
  labelled as outside the record.
- **Where the record cannot answer**, say so, and say what would: a new analysis (analyze) or a
  new interpretation (interpret). Offer it; do not start it.

A query ends with its answer. It produces no report and no report file.
