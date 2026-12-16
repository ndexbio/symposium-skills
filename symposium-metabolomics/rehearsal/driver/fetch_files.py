#!/usr/bin/env python3
"""Fetch the files the given goals' graphs cite, for extract_record.py's --files.

    fetch_files.py --record <record dir> --out <dir> --user-context <community>/<handle>
                   --goal <goal> [--goal ...]

<record dir> is a member's synced copy of the record, one JSON file per artifact. Each Content
whose location is in the community's file store (`symposium-data:`) is fetched with Symposium's
`data get` and saved as `<artifact name>.<content name>`, for each artifact in the graph of the goals given (Symposium's
`graph`, every version): the community holds other runs' goals, whose files are not fetched. A
file already there is kept. Prints
one line per file and a count; exits 1 when any fetch failed.

SYMPOSIUM names the Symposium command (default: the machine-wide skill's main.py).
"""

import argparse
import json
import os
import pathlib
import shlex
import subprocess
import sys

SYMPOSIUM = os.environ.get("SYMPOSIUM") or f"python3 {pathlib.Path.home()}/.claude/skills/symposium/scripts/main.py"


def in_graph(record, goals, user_context):
    """The names in the graph of the goals given, every version; None where Symposium refused."""
    r = subprocess.run(shlex.split(SYMPOSIUM) + ["graph", *[x for g in goals for x in ("--goal", g)], "--versions",
                                                 "--record", str(record), "--user-context", user_context],
                       capture_output=True, text=True)
    try:
        return {e["name"] for e in json.loads(r.stdout)["artifacts"]}
    except (ValueError, KeyError, TypeError):
        print(f"FAIL the graph of {goals}: {(r.stdout + r.stderr).strip()[-200:]}")
        return None


def cited(record, keep):
    """(artifact name, content name, location) for every file-store Content of the artifacts kept."""
    for p in sorted(pathlib.Path(record).glob("*.json")):
        try:
            o = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        name = (o.get("artifact") or {}).get("name")
        if not name or name not in keep:
            continue
        for c in o.get("objects") or []:
            loc = str(c.get("location") or "")
            if c.get("type") == "Content" and loc.startswith("symposium-data:"):
                yield name, c["name"], loc


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--record", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--user-context", required=True)
    ap.add_argument("--goal", action="append", required=True)
    a = ap.parse_args(argv)
    keep = in_graph(a.record, a.goal, a.user_context)
    if keep is None:
        return 1
    out = pathlib.Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    got = failed = 0
    for name, content, loc in cited(a.record, keep):
        dest = out / f"{name}.{content}"
        if dest.is_file() and dest.stat().st_size:
            got += 1
            continue
        r = subprocess.run(shlex.split(SYMPOSIUM) + ["data", "get", loc, "--out", str(dest),
                                                     "--user-context", a.user_context],
                           capture_output=True, text=True)
        if r.returncode == 0 and dest.is_file():
            got += 1
        else:
            failed += 1
            print(f"FAIL {name}.{content} {loc}: {(r.stdout + r.stderr).strip()[-200:]}")
    print(f"fetched {got} file(s) into {out}; {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
