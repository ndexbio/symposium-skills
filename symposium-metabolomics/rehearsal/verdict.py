#!/usr/bin/env python3
"""The rehearsal's last line: its status, mechanical, from its checks.

    verdict.py --checks <every check's output> --steps "<the planned steps>" [--hard-stop <reason>]

The status is by tier (REHEARSAL.md, "The verdict"):

- **Validity** (G1): where it fails, the result cannot be trusted (a run on another model says
  nothing about the one the skill is rehearsed for): "result not valid".
- **Every other check decides**: each check of each planned step (CHECKS_OF) passes, or the
  rehearsal fails. A check its step should have written and did not (the step not reached, a
  hard stop) is NOT FOUND, and fails. A step the rehearsal skips by design (analyze, with
  --library) is not planned, so its checks are not expected.
- **A hard stop** fails the rehearsal, and is named.

Every check is structural (REHEARSAL.md, "What the rehearsal checks"); the checks above this line
carry each failure's evidence. Prints one line; exits 0 for a pass, 1 for a failure.
"""

import argparse
import pathlib
import re
import sys

VALIDITY = ("G1",)
# the checks each step writes (rehearse.sh's STEPS); a step not named here writes none
CHECKS_OF = {
    "check_analyze": ("A1", "A2", "A4", "A5", "A6", "A7"),
    "check_interpret": ("I1", "I3", "I4", "I5", "I7"),
    "query": ("Q1",),
    "check_query": ("Q1",),
    "summary": ("G1",),
}
#: with --reuse, check_analyze also writes A8, the reuse by link-back copy
REUSE_CHECKS = ("A8",)


def results(checks):
    """Each check row's id and result: `<RESULT> <id> ...`; where an id has several rows, the worst
    stands (FAIL, then NOT FOUND, then PASS)."""
    worst = {"PASS": 0, "NOT FOUND": 1, "FAIL": 2}
    out = {}
    for m in re.finditer(r"^(PASS|FAIL|NOT FOUND)\s+([A-Z]\d+)\b", checks, re.M):
        r, i = m.group(1), m.group(2)
        if worst[r] >= worst.get(out.get(i), -1):
            out[i] = r
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--checks", required=True)
    ap.add_argument("--steps", required=True, help="the planned steps, separated by spaces")
    ap.add_argument("--hard-stop", default="")
    ap.add_argument("--reuse", action="store_true", help="the rehearsal ran with --reuse: A8 is expected")
    a = ap.parse_args(argv)
    path = pathlib.Path(a.checks)
    got = results(path.read_text(encoding="utf-8") if path.is_file() else "")
    expected = []
    for step in a.steps.split():
        planned = CHECKS_OF.get(step, ()) + (REUSE_CHECKS if a.reuse and step == "check_analyze" else ())
        expected += [i for i in planned if i not in expected]
    invalid = [i for i in VALIDITY if got.get(i) == "FAIL"]
    bad = [f"{i} {got.get(i, 'NOT FOUND')}" for i in expected if i not in VALIDITY and got.get(i) != "PASS"]
    bad += [f"{i} NOT FOUND" for i in VALIDITY if i in expected and i not in got]
    if invalid:
        print(f"Rehearsal FAILED: result not valid ({', '.join(invalid)} failed)"
              + (f"; also not passing: {', '.join(bad)}" if bad else "")
              + (f"; hard stop: {a.hard_stop}" if a.hard_stop else ""))
        return 1
    if bad or a.hard_stop:
        print("Rehearsal FAILED: " + "; ".join(([", ".join(bad)] if bad else [])
                                              + ([f"hard stop: {a.hard_stop}"] if a.hard_stop else [])))
        return 1
    print("Rehearsal passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
