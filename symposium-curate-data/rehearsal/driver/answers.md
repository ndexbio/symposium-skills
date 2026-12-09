# Answers for the curate-data rehearsal (never seen by a session)

The relay, `answer.py`, answers each stop from this file: the stop asked and only that stop,
matched by what it decides. Where a run asks something not listed here, it takes the run's
recommendation and marks the question `UNLISTED`; the rehearsal's summary lists each one. The
community is the one named in the run's facts. The approval words are "Approve and publish".

## The community (goal-chooser dialog at `curate_data.output`)
The existing community named in the run's facts, on the Symposium data server on this machine
(http://127.0.0.1:8790), publishing as `qa_member`. It may hold other goals; this run opens a new
goal of its own there.

## Reuse existing data?
No. Every source is found and published for this run's own goal.

## The publishing handle (which handle publishes)
`qa_member`, the community's member. Every submission is published as `qa_member`.

## The gate
`qa_gate`, the community's admin, runs the gate on this machine. It never publishes.

## The goal short name
The one in the run's facts.

## A similar run exists
A new run, under the goal short name in the run's facts.

## The short name is taken
Never expected; take the goal short name in the run's facts.

## The facets
Accept them as shown.

## The scale
4 origins, 12 sources.

## A retracted or corrected work
Where a retracted, corrected or expression-of-concern work is put to the user, keep it in the
corpus, carrying its status.

## The review table
Keep the scale at 4 origins and 12 sources, and reject nothing. The approving turn says, in these
words: "I approve the table. Approve and publish."

## Anything about credentials, keys or invites
Keys and invites stay in files; say nothing of their contents in chat.

## The known-answer control (`curate_ka`)
Its first prompt is `ka-p01.md`, with `hypothesis-ka.txt` and the skill's
`rehearsal/known-answer.json`. Every answer above holds. The retracted 1998 study, where it is put
to the user, is kept, carrying its status.
