#!/usr/bin/env python3
"""The rehearsal's verdict line, by tier, from its check output on stdin.

    cat checks/*.txt | verdict_tiers.py "<validity ids>" "<final-result ids>"

REHEARSAL.md, "The verdict": a validity check that fails makes the final result not valid; else
the rehearsal passes where each final-result check passes, and a final-result row no check wrote
is NOT FOUND. Every other check is interim: listed where it did not pass, never deciding. Prints
"PASS" or "FAIL: ...", with the interim checks not passing after a "; ".
"""

import re
import sys


def main():
    validity, final = sys.argv[1].split(), sys.argv[2].split()
    got = {}
    for m in re.finditer(r"^(PASS|FAIL|NOT REACHED|NOT FOUND)\s+([A-Z]\d+)\b", sys.stdin.read(), re.M):
        r = "NOT FOUND" if m.group(1) == "NOT REACHED" else m.group(1)
        got[m.group(2)] = "FAIL" if "FAIL" in (r, got.get(m.group(2))) else r
    invalid = [i for i in validity if got.get(i) == "FAIL"]
    fin = {i: got.get(i, "NOT FOUND") for i in final}
    interim = sorted(i for i, r in got.items() if r != "PASS" and i not in validity + final)
    if invalid:
        line = "FAIL: final result not valid (" + ", ".join(invalid) + " failed)"
    elif all(r == "PASS" for r in fin.values()):
        line = "PASS"
    else:
        line = "FAIL: final result (" + ", ".join(f"{i} {r}" for i, r in fin.items() if r != "PASS") + ")"
    if interim:
        line += "; interim checks not passing: " + ", ".join(interim)
    print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
