#!/usr/bin/env python3
"""The rehearsal's last line: its net status, and for a failure, the root cause to fix first.

    verdict.py --checks <every check's output> --steps <the steps file> [--hard-stop <reason>]

The status is mechanical: the rehearsal passed where no hard stop ended it, every step ran, and
every check passed. A check that FAILED or was NOT FOUND, a step NOT REACHED, or a hard stop
makes it fail. For a failure, a separate headless agent session, with no tools, reads the checks
and the steps and names, in one line, the root cause it sees: it explains the status and never
sets it. Prints one line; exits 0 for a pass, 1 for a failure.
"""

import argparse
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "driver"))
from answer import ask  # noqa: E402  (the relay's headless agent, with every tool disallowed)

PROMPT = """A rehearsal of a scientific skill has failed. Below are its steps and the results of its
milestone checks, each PASS, FAIL or NOT FOUND, with what failed under it; JUDGED rows are for
reading and decide nothing.

In one line, name the root cause you see for the failures: the one fault that, fixed, would most
likely clear them, and whether it is in the skill's run or in the rehearsal's own checking (a
NOT FOUND usually means the check could not find a value the run published, not that the value
is wrong). Then say to fix that first and run the rehearsal again to re-verify. One line, no
preamble.

=== Hard stop ===
{hard}

=== Steps ===
{steps}

=== Checks ===
{checks}
"""


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--checks", required=True)
    ap.add_argument("--steps", required=True)
    ap.add_argument("--hard-stop", default="")
    a = ap.parse_args(argv)
    read = lambda p: pathlib.Path(p).read_text(encoding="utf-8") if pathlib.Path(p).is_file() else ""
    checks, steps = read(a.checks), read(a.steps)
    failing = re.findall(r"^(?:FAIL|NOT FOUND)\b.*$", checks, re.M)
    unreached = [s for s in steps.splitlines() if s.split("|")[1:2] in (["FAIL"], ["NOT REACHED"])]
    if not (a.hard_stop or failing or unreached or not checks.strip()):
        print("Rehearsal passed.")
        return 0
    try:
        text, _ = ask(PROMPT.format(hard=a.hard_stop or "none", steps=steps or "none", checks=checks[:80000] or "no check ran"))
        line = " ".join(text.split())
    except (RuntimeError, ValueError) as e:
        line = f"(the verdict agent could not run: {e})"
    print(f"Rehearsal FAILED. {line}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
