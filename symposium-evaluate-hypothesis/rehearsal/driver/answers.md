# Answers for the evaluate-hypothesis rehearsal (never seen by a session)

The relay, `answer.py`, answers each stop from this file: the stop asked and only that stop,
matched by what it decides. Where a run asks something not listed here, it takes the run's
recommendation and marks the question `UNLISTED`; the rehearsal's summary lists each one. The
communities are the ones named in the run's facts. The approval words are "I approve the roster."
for an evaluation and "Approve and publish" for a corpus run.

## The corpus run (`corpus_ka`), made with the curation skill

- **The community:** the existing corpus community named in the run's facts, on the Symposium
  data server on this machine (http://127.0.0.1:8790), publishing as `qa_member`. It may hold
  other goals; this run opens a new goal of its own there.
- **Reuse existing data?** No. Every source is found and published for this run's own goal.
- **The goal short name:** the one in the run's facts. A similar run exists: a new run, under that
  short name. The short name is taken: never expected; take the name in the run's facts.
- **The publishing handle (which handle publishes):** `qa_member`, the community's member. Every
  submission is published as `qa_member`.
- **The gate:** `qa_gate`, the community's admin, runs the gate on this machine. It never publishes.
- **The facets:** right as shown.
- **The scale:** 4 origins, 12 sources.
- **A retracted or corrected work:** keep it in the corpus, carrying its status.
- **The review table:** keep the scale at 4 origins and 12 sources; no retries; reject nothing.
  The approving turn says, in these words: "I approve the table. Approve and publish."

## The evaluation (`eval_ka`)

- **The corpus skill:** the default, `symposium-curate-data`.
- **The corpus goals:** the corpus goal named in the run's facts, in the corpus community named
  there; no other.
- **The eval community:** the existing eval community named in the run's facts, on the data server
  on this machine. It may hold earlier evaluations.
- **The goal short name:** the one in the run's facts. The short name is taken: never expected;
  take the name in the run's facts.
- **A similar evaluation exists:** a new run, under the short name in the run's facts.
- **The eval gate:** `evaladmin`, the eval community's admin, runs the gate on this machine.
- **An earlier evaluation to build on:** none.
- **The roster:** the defaults; members who exist stay, and only the missing are invited. The
  approving turn says, in these words: "I approve the roster."
- **The claim set and criteria:** approve.
- **Corpus coverage, where it stops:** continue.

## Anything about credentials, keys or invites

Keys and invites stay in files; say nothing of their contents in chat.
