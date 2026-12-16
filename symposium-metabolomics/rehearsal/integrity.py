#!/usr/bin/env python3
"""The rehearsal's integrity check (G1): every session ran on the chosen model.

    integrity.py --runs <runs/rehearsal> --model <model id>

Reads every turn's event stream under --runs (`<run>/turnNN.jsonl`): the model is the one each
turn's init event reports. Prints one check line, in compare.py's form, and exits 0 when it
passes. A FAIL here makes the rehearsal FAIL, whatever else passed: a run on another model says
nothing about the one the skill is rehearsed for.
"""

import argparse
import json
import pathlib
import sys


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--runs", required=True)
    ap.add_argument("--model", required=True)
    a = ap.parse_args(argv)
    models, turns = {}, 0
    for path in sorted(pathlib.Path(a.runs).glob("*/turn*.jsonl")):
        turns += 1
        for line in open(path, encoding="utf-8"):
            try:
                o = json.loads(line)
            except ValueError:
                continue
            if o.get("type") == "system" and o.get("subtype") == "init":
                models.setdefault(o.get("model"), set()).add(path.parent.name)
    other = {str(m): sorted(r) for m, r in models.items() if m != a.model}
    ok = turns > 0 and not other
    status = "PASS" if ok else ("NOT FOUND" if turns == 0 else "FAIL")
    print(f"{status:<10} G1 Integrity: every session on the chosen model")
    if other:
        print(f"             FAIL: sessions on another model than {a.model}: {other}")
    if turns == 0:
        print(f"             NOT FOUND: no turn's event stream under {a.runs}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
