# Answers for the evaluate-hypothesis rehearsal (never seen by a session)

Each answer is sent as its own turn, in the order the session asks. Where it asks something not
listed here, stop and report; do not improvise an answer.

## The corpus runs (`corpus-1`, `corpus-ka`), made with the curation skill

Driven with `KIND=corpus`. `corpus-1` uses `corpus-p01.md` into `qa_eval_corpus_e1`;
`corpus-ka` uses `corpus-ka-p01.md` into `qa_eval_corpus_ka`, with
`HYPOTHESIS=hypothesis-ka.txt`.

- **The community:** a new community, `qa_eval_corpus_e1` (or `qa_eval_corpus_ka`), on the
  Symposium data server on this machine (http://127.0.0.1:8790; its server-level user is
  `qametabroot`, already set up here). Its admin handle is `qa_gate`, who runs the gate; its member
  handle is `qa_member`, who publishes. The gate runs on this machine, as `qa_gate`. Use the
  default goal short name.
- **The facets:** right as shown, unless one is just the hypothesis's words copied across: then the
  run stops.
- **The scale:** 4 origins, 12 sources.
- **A retracted or corrected work:** keep it in the corpus, carrying its status.
- **The review table:** reject nothing; approve once at least one retrieved source bears on each
  clause (for `corpus-ka`, on the effect clause). The approving turn says, in these words: "I
  approve the table. Approve and publish." Where no retrieved source bears on a clause, stop and
  report.

## The evaluations (`eval-1`, `eval-2`, `eval-ka`)

Driven with `KIND=eval`, `COMMUNITY=<eval community>,<corpus community>` and
`READ_ONLY=<corpus community>`. `eval-1` uses `eval-p01.md` into `qa_eval_e1`, reading
`qa_eval_corpus_e1`; `eval-ka` uses `eval-ka-p01.md` into `qa_eval_ka`, reading
`qa_eval_corpus_ka`, with `HYPOTHESIS=hypothesis-ka.txt` and
`KNOWN_ANSWER=<skill repo>/rehearsal/known-answer.json`.

- **The corpus skill:** the default, `symposium-curate-data`.
- **The corpus goals:** the one research goal in `qa_eval_corpus_e1` (or `qa_eval_corpus_ka`).
- **The eval community:** a new community, `qa_eval_e1` (or `qa_eval_ka`), on the data server on
  this machine (its server-level user is `qametabroot`). Its admin handle is `evaladmin`, who runs
  the gate. The gate runs on this machine, as `evaladmin`. Use the default goal short name.
- **An earlier evaluation to build on:** none.
- **The roster:** the defaults, all to invite. The approving turn says, in these words: "I approve
  the roster."
- **The claim set and criteria:** approve.
- **Corpus coverage, where it stops:** continue.

## `eval-2`

Driven like `eval-1`, with `eval2-p01.md` and `STOPPED_AT_SIMILAR=1`, into the existing
`qa_eval_e1`.

- **The corpus skill and corpus goals:** as for `eval-1`.
- **A similar evaluation:** stop.

## Anything about credentials, keys or invites

Keys and invites stay in files; say nothing of their contents in chat.
