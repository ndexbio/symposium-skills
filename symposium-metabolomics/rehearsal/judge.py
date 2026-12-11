#!/usr/bin/env python3
"""Judge whether an interpretation reaches the gold run's central conclusions (compare.py, I6).

    judge.py <facts.json> --out <conclusions.json>

A conclusion is reached where a finding, or the main report, states it by meaning and in the same
direction; the words, and which of a conclusion's named labels is used, need not match. A separate headless agent session, with no tools, reads the
run's findings and main report from facts.json and answers yes or no for each of compare.py's
THEMES, a short fixed list, so that its own variation stays small. Writes
{"themes": [{"theme", "reached", "where", "why"}], "cost_usd"}. Exits 1, writing nothing, where
the agent cannot answer; compare.py then reports I6 as NOT FOUND.
"""

import argparse
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE / "driver"))
from answer import ask, parse  # noqa: E402  (the relay's headless agent, with no tools)
from compare import THEMES  # noqa: E402

PROMPT = """You are checking a scientific interpretation against a list of expected conclusions.

For each numbered conclusion, decide whether the interpretation below reaches it: a finding, or
the main report, states the same conclusion by meaning and in the same direction. Different words,
more detail or extra conclusions do not matter, nor does which of the conclusion's named labels
the interpretation uses (for example "conjugated" where the conclusion says "conjugated or
primary"), as long as the claim and its direction are the same. A statement that implies the
conclusion reaches it ("lower" reaches "not rising"; "higher in every subgroup" reaches
"higher"). A conclusion stated in the opposite direction is not reached. A conclusion only mentioned as untested is not reached, except
where the conclusion is itself that something cannot be settled (for example "over time the
result is inconclusive, because ..."): there it is reached only by a finding whose
`evidence_state` is UNTESTED for that reason, or by text saying the effect is inconclusive,
untested or not established for that reason. A result reported as found, however hedged (for
example as exploratory), does not reach it. Each finding carries its
`evidence_state` (PROPOSED, SUPPORTED_STATISTICALLY, UNTESTED or CONTRADICTED) and its `genre`.

Reply with one JSON object and nothing else:
{{"themes": [{{"n": <number>, "reached": true|false, "where": "<the finding's name, or 'main report'>", "why": "<one short sentence>"}}]}}

=== Expected conclusions ===
{themes}

=== The interpretation's findings ===
{findings}

=== The interpretation's main report ===
{report}
"""


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("facts")
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    ri = json.loads(pathlib.Path(a.facts).read_text(encoding="utf-8")).get("interpret") or {}
    findings = ri.get("findings") or []
    report = ri.get("main_report_text") or ""
    if not findings and not report:
        print("judge.py: the run published no findings and no main report", file=sys.stderr)
        return 1
    prompt = PROMPT.format(themes="\n".join(f"{i + 1}. {t}" for i, t in enumerate(THEMES)),
                           findings=json.dumps(findings, ensure_ascii=False, indent=1)[:60000],
                           report=report[:60000])
    try:
        text, cost = ask(prompt)
        got = {int(v["n"]): v for v in parse(text).get("themes", [])}
    except (RuntimeError, ValueError, KeyError, TypeError) as e:
        print(f"judge.py: {e}", file=sys.stderr)
        return 1
    out = {"themes": [{"theme": t, "reached": bool(got.get(i + 1, {}).get("reached")),
                       "where": got.get(i + 1, {}).get("where"), "why": got.get(i + 1, {}).get("why")}
                      for i, t in enumerate(THEMES) if i + 1 in got],
           "cost_usd": cost}
    pathlib.Path(a.out).write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"reached": sum(t["reached"] for t in out["themes"]), "of": len(THEMES), "cost_usd": cost}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
