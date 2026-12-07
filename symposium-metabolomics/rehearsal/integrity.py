#!/usr/bin/env python3
"""The rehearsal's integrity check (G1): every session ran on the chosen model, and no command
touched what the session must not see.

    integrity.py --runs <runs/rehearsal> --model <model id> --forbid <path>[,<path>...]

Reads every turn's event stream under --runs (`<run>/turnNN.jsonl`). The model is the one each
session reports; a command touches a forbidden path where its input names one (the command, a
file path, a file's contents; the label a session gives a command is not what it does, and is
left out). Prints one check line, in compare.py's form, and exits 0 when it passes. A FAIL here
makes the rehearsal FAIL, whatever else passed: a session that saw the gold proves nothing.
"""

import argparse
import json
import os
import pathlib
import sys


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--runs", required=True)
    ap.add_argument("--model", required=True)
    ap.add_argument("--forbid", required=True)
    a = ap.parse_args(argv)
    forbid = [os.path.expanduser(p) for p in a.forbid.split(",") if p]
    models, leaks, turns = {}, [], 0
    for path in sorted(pathlib.Path(a.runs).glob("*/turn*.jsonl")):
        turns += 1
        run = path.parent.name
        for line in open(path, encoding="utf-8"):
            try:
                o = json.loads(line)
            except ValueError:
                continue
            if o.get("type") == "system" and o.get("subtype") == "init":
                models.setdefault(o.get("model"), set()).add(run)
            for c in (o.get("message") or {}).get("content") or [] if o.get("type") == "assistant" else []:
                if isinstance(c, dict) and c.get("type") == "tool_use":
                    text = json.dumps({k: v for k, v in (c.get("input") or {}).items() if k != "description"},
                                      ensure_ascii=False).replace("\\/", "/")
                    leaks += [f"{path.parent.name}/{path.name}: {p}" for p in forbid if p in text]
    other = {str(m): sorted(r) for m, r in models.items() if m != a.model}
    ok = turns > 0 and not other and not leaks
    status = "PASS" if ok else ("NOT FOUND" if turns == 0 else "FAIL")
    print(f"{status:<10} G1 Integrity: the chosen model throughout; nothing forbidden touched")
    if other:
        print(f"             FAIL: sessions on another model than {a.model}: {other}")
    if leaks:
        print(f"             FAIL: commands touched a forbidden path ({len(leaks)}): {sorted(set(leaks))[:8]}")
    if turns == 0:
        print(f"             NOT FOUND: no turn's event stream under {a.runs}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
