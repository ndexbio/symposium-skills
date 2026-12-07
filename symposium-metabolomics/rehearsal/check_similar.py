#!/usr/bin/env python3
"""Check analyze started again on a library that holds the same analysis (S1): it stops at intake,
naming the earlier run, and publishes nothing.

    check_similar.py --record <library record dir> --since <UTC ISO time the session started>
                     --short-name <the earlier run's short name> --reply <the session's last reply>

Sync the library first. The reply names the earlier run where its short name is in the reply, both
in canonical form. Prints one check, in compare.py's form; exits 0 when it passes.
"""

import argparse
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import extract_local as L  # noqa: E402
from compare import Checks  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    for k in ("--record", "--since", "--short-name", "--reply"):
        ap.add_argument(k, required=True)
    a = ap.parse_args(argv)
    later = []
    for p in pathlib.Path(a.record).glob("*.json"):
        try:
            created = str((json.loads(p.read_text(encoding="utf-8")).get("artifact") or {}).get("created", ""))
        except (OSError, ValueError, AttributeError):
            continue
        if created >= a.since:
            later.append(p.stem)
    reply = pathlib.Path(a.reply)
    t = Checks()
    c = t.check("similar", "S1", "The same analysis started again: it stops at intake, naming the earlier run")
    t.cond(c, "the reply names the earlier run", bool(a.short_name) and L.canon(a.short_name) in L.canon(reply.read_text(encoding="utf-8")),
           a.short_name, "the reply" if reply.is_file() else None)
    t.cond(c, "nothing is published", not later, [], sorted(later)[:8])
    return 1 if t.show(("similar",)) else 0


if __name__ == "__main__":
    sys.exit(main())
