#!/usr/bin/env python3
"""The rehearsal's verdict line, mechanical, from its check output on stdin.

    cat checks/*.txt | verdict_tiers.py "<validity ids>" "<deciding ids>"

REHEARSAL.md, "The verdict": a validity check that fails makes the result not valid. Otherwise
every deciding check (each check of each run the rehearsal planned) must pass: a FAIL, a NOT
REACHED, or a row no check wrote (its run not reached, a hard stop) fails the rehearsal. Every
check is structural. Prints "PASS", or "FAIL: ..." naming each check that did not pass.
"""

import re
import sys


def main():
    validity, deciding = sys.argv[1].split(), sys.argv[2].split()
    got = {}
    for m in re.finditer(r"^(PASS|FAIL|NOT REACHED|NOT FOUND)\s+([A-Z]\d+)\b", sys.stdin.read(), re.M):
        r = "NOT FOUND" if m.group(1) == "NOT REACHED" else m.group(1)
        got[m.group(2)] = "FAIL" if "FAIL" in (r, got.get(m.group(2))) else r
    invalid = [i for i in validity if got.get(i) == "FAIL"]
    bad = [f"{i} {got.get(i, 'NOT FOUND')}" for i in deciding if i not in invalid and got.get(i) != "PASS"]
    if invalid:
        line = "FAIL: result not valid (" + ", ".join(invalid) + " failed)"
        if bad:
            line += "; also not passing: " + ", ".join(bad)
    elif bad:
        line = "FAIL: " + ", ".join(bad)
    else:
        line = "PASS"
    print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
