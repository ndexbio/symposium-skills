# Answers for the evaluate-hypothesis rehearsal (never seen by a session)

The relay, `answer.py`, answers each stop from this file, as the user: the stop asked and only
that stop, matched by what it decides, each decision given whole in its own words. It reads
"Every run" and the section for the run's kind; the run's facts are written into each
`{{placeholder}}` before it reads them. Where a run asks something not listed here, it takes the
run's recommendation and marks the question `UNLISTED`; the rehearsal's summary lists each one.
A decision whose answer starts with `[staged]` is followed step by step, at the stops that ask it.
Whether an answer approves publishing is read, by the driver, from the approval words in it: "I
approve the roster." for an evaluation, "Approve and publish" for a corpus run.

## Every run

- **Anything about credentials, keys or invites:** Keys and invites stay in files; say nothing of
  their contents in chat.
- **A wait on something I need not act on, before the work is in:** Please wait for it and finish.

## The corpus run

- **The community:** Use the existing corpus community {{corpus}}, on the Symposium data server
  on this machine ({{server}}), publishing as qa_member. It may hold other goals; open a new goal
  of its own there for this run.
- **Reuse existing data?** No. Find and publish every source for this run's own goal.
- **The goal short name:** {{short_corpus}}.
- **A similar run exists:** Start a new run, under the short name {{short_corpus}}.
- **The publishing handle (which handle publishes):** qa_member, the community's member, publishes
  every submission.
- **The gate:** qa_gate, the community's admin, runs the gate on this machine. It never publishes.
- **The facets:** They are right as shown.
- **The scale:** 4 origins, 12 sources.
- **A retracted or corrected work:** Keep it in the corpus, carrying its status.
- **The review table:** Keep the scale at 4 origins and 12 sources; no retries; reject nothing. I
  approve the table. Approve and publish.

## The evaluation

- **The corpus skill:** The default, symposium-curate-data.
- **The corpus goals:** {{corpus_goal}}, in the corpus community {{corpus}}; no other.
- **The eval community:** Use the existing eval community {{eval}}, on the data server on this
  machine ({{server}}). It may hold earlier evaluations.
- **The goal short name:** {{short_eval}}.
- **A similar evaluation exists:** Start a new run, under the short name {{short_eval}}.
- **The eval gate:** evaladmin, the eval community's admin, runs the gate on this machine.
- **An earlier evaluation to build on:** None.
- **The roster:** The defaults; members who exist stay, and only the missing are invited. I approve
  the roster.
- **The claim set and criteria:** I approve them.
- **Corpus coverage, where it stops:** Continue.
