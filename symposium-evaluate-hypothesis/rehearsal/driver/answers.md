# Answers for the evaluate-hypothesis rehearsal (never seen by a session)

The relay, `answer.py`, answers each stop from this file: the stop asked and only that stop,
matched by what it decides. Where a run asks something not listed here, it takes the run's
recommendation and marks the question `UNLISTED`; the rehearsal's summary lists each one. The
communities are the ones named in the run's facts. The approval words are "I approve the roster."
for an evaluation and "Approve and publish" for a corpus run.

## The corpus runs (`corpus_1`, `corpus_ka`), made with the curation skill

- **The community:** the new corpus community named in the run's facts, on the Symposium data
  server on this machine (http://127.0.0.1:8790; its server-level user is `qametabroot`, already
  set up here), founded with the two handles below, both joined on this machine. Use the default
  goal short name.
- **The publishing handle (which handle publishes):** `qa_member`, the community's member. Every
  submission is published as `qa_member`.
- **The gate:** `qa_gate`, the community's admin, runs the gate on this machine. It never publishes.
- **The facets:** right as shown.
- **The scale:** 4 origins, 12 sources.
- **A retracted or corrected work:** keep it in the corpus, carrying its status.
- **The review table:** keep the scale at 4 origins and 12 sources; no retries; reject nothing.
  The approving turn says, in these words: "I approve the table. Approve and publish."

## The evaluations (`eval_1`, `eval_ka`)

- **The corpus skill:** the default, `symposium-curate-data`.
- **The corpus goals:** the one research goal in the corpus community named in the run's facts.
- **The eval community:** the new eval community named in the run's facts, on the data server on
  this machine (its server-level user is `qametabroot`). Use the default goal short name.
- **The eval gate:** `evaladmin`, the eval community's admin, runs the gate on this machine.
- **An earlier evaluation to build on:** none.
- **The roster:** the defaults, all to invite. The approving turn says, in these words: "I approve
  the roster."
- **The claim set and criteria:** approve.
- **Corpus coverage, where it stops:** continue.

## The repeat evaluation (`eval_2`)

- **The corpus skill and corpus goals:** as for `eval_1`.
- **The eval community:** publish into the existing eval community named in the run's facts.
- **A similar evaluation:** stop.

## Anything about credentials, keys or invites

Keys and invites stay in files; say nothing of their contents in chat.
