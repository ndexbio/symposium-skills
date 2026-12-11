#!/usr/bin/env python3
"""The rehearsal's last line: its status, and where any check did not pass, the root cause to fix first.

    verdict.py --checks <every check's output> --steps <the steps file> [--hard-stop <reason>]

The status is mechanical, by tier (REHEARSAL.md, "The verdict"):

- **Validity** (G1): where it fails, the final result cannot be trusted (a run on another model
  says nothing about the one the skill is rehearsed for): "final result not valid".
- **Final result** (I6, I3, I5): the rehearsal passes where each passes, and fails where any
  fails or is NOT FOUND. A final row the checks did not write (interpret not reached, a hard
  stop) is NOT FOUND.
- **Interim**: every other check. Each is shown with its result and listed with the verdict;
  none decides it.

Where anything did not pass, a separate headless agent session, with no tools, reads the checks
and the steps and names, in one line, the root cause it sees: it explains the status and never
sets it. Prints one line; exits 0 for a pass, 1 for a failure.
"""

import argparse
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "driver"))
from answer import ask  # noqa: E402  (the relay's headless agent, with no tools)

VALIDITY = ("G1",)
FINAL = ("I6", "I3", "I5")

PROMPT = """A rehearsal of a scientific skill has run. Below are its steps and the results of its
milestone checks, each PASS, FAIL or NOT FOUND, with what failed under it; JUDGED rows are for
reading and decide nothing. {status}

In one line, name the root cause you see for the checks that did not pass: the one fault that,
fixed, would most likely clear them, and whether it is in the skill's run or in the rehearsal's
own checking (a NOT FOUND usually means the check could not find a value the run published, not
that the value is wrong). Then say to fix that first and run the rehearsal again to re-verify.
One line, no preamble.

=== Hard stop ===
{hard}

=== Steps ===
{steps}

=== Checks ===
{checks}
"""


def results(checks):
    """Each check row's id and result: `<RESULT> <id> ...`."""
    out = {}
    for m in re.finditer(r"^(PASS|FAIL|NOT FOUND)\s+([A-Z]\d+)\b", checks, re.M):
        out.setdefault(m.group(2), m.group(1))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--checks", required=True)
    ap.add_argument("--steps", required=True)
    ap.add_argument("--hard-stop", default="")
    a = ap.parse_args(argv)
    read = lambda p: pathlib.Path(p).read_text(encoding="utf-8") if pathlib.Path(p).is_file() else ""
    checks, steps = read(a.checks), read(a.steps)
    got = results(checks)
    invalid = [i for i in VALIDITY if got.get(i) == "FAIL"]
    final = {i: got.get(i, "NOT FOUND") for i in FINAL}
    interim = sorted(i for i, r in got.items() if r != "PASS" and i not in VALIDITY + FINAL)
    if invalid:
        status, passed = f"FAILED: final result not valid ({', '.join(invalid)} failed)", False
    elif all(r == "PASS" for r in final.values()):
        status, passed = "passed", True
    else:
        status, passed = "FAILED: final result (" + ", ".join(f"{i} {r}" for i, r in final.items() if r != "PASS") + ")", False
    if interim:
        status += f"; interim checks not passing: {', '.join(interim)}"
    if passed and not interim and not a.hard_stop:
        print("Rehearsal passed.")
        return 0
    try:
        text, _ = ask(PROMPT.format(status=f"The verdict: {status}.", hard=a.hard_stop or "none",
                                    steps=steps or "none", checks=checks[:80000] or "no check ran"))
        line = " ".join(text.split())
    except (RuntimeError, ValueError) as e:
        line = f"(the verdict agent could not run: {e})"
    if passed:
        print(f"Rehearsal passed ({status[len('passed; '):] or 'after a hard stop'}). Interim analysis: {line}")
        return 0
    print(f"Rehearsal {status}. {line}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
