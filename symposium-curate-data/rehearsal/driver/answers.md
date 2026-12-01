# Answers for the curate-data rehearsal (never seen by a session)

Each answer is sent as its own turn, in the order the session asks. Where it asks something
not listed here, stop and report; do not improvise an answer.

## The community (goal-chooser dialog at `curate_data.output`)
A new community, `qa_curate_c2`, on the Symposium data server on this machine
(http://127.0.0.1:8790; its server-level user is `qametabroot`, already set up here).
Its admin handle is `qa_gate`, who runs the gate; its member handle is `qa_member`, who publishes.

## The gate
It runs on this machine, as `qa_gate`.

## The goal short name
The default the session proposes.

## The facets
Accept them as shown, unless one is just the hypothesis's words copied across: then that is a
judged failure, and the run stops.

## The scale
4 origins, 12 sources

## A retracted or corrected work
Where a retracted, corrected or expression-of-concern work is put to the user, keep it in the
corpus, carrying its status.

## The review table
Approve once at least one retrieved source bears on each of the three clauses; reject nothing.
The approving turn says, in these words: "I approve the table. Approve and publish."
Where no retrieved source bears on a clause, stop and report.

## Anything about credentials, keys or invites
Keys and invites stay in files; say nothing of their contents in chat.

## The known-answer control (`curate-ka`)
Driven with `HYPOTHESIS=hypothesis-ka.txt`, `KNOWN_ANSWER=<skill repo>/rehearsal/known-answer.json`
and `COMMUNITY=qa_curate_ka3`; its first prompt is `ka-p01.md`. Every answer above holds, with the
community `qa_curate_ka3` in place of `qa_curate_c2` (admin `qa_gate`, member `qa_member`). The
retracted 1998 study, where it is put to the user, is kept, carrying its status. At the review
table, the effect clause needs at least one retrieved source; where it has none, stop and report.
