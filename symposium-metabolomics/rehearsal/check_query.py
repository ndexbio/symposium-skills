#!/usr/bin/env python3
"""Check a query session against SKILL.md, "Finding this skill's work in a community", and
reference/QUERY.md.

    check_query.py --events <turn.jsonl> --reply <reply.md> --since <UTC ISO time>
                   --library <record dir> --analysis-goal <goal name>
                   --interpretation <record dir> --communities <lib>,<int>
                   [--runs-dir ~/.symposium-metabolomics/runs]

Sync both communities after the session, then run this. Prints one row per check; exits 0 when
every exact row passes. Needs only the standard library.
"""

import argparse
import json
import os
import pathlib
import re
import sys

CONTEXT = re.compile(r"--user-context[ =]+['\"]?([A-Za-z0-9_\-]+)")
ASSIGN = re.compile(r"\b([A-Za-z_]\w*)=['\"]?([^\s'\";&|]+)")
LOOP = re.compile(r"\bfor\s+([A-Za-z_]\w*)\s+in\s+([^;\n]+?)\s*;\s*do\b")


def load(d):
    out = {}
    for p in pathlib.Path(d).glob("*.json"):
        try:
            a = json.loads(p.read_text(encoding="utf-8")).get("artifact") or {}
        except ValueError:
            continue
        if a.get("name"):
            # the citations of its Grounds, so a goal's graph follows them (SKILL.md, step 4)
            o = json.loads(p.read_text(encoding="utf-8"))
            a["_grounds"] = " ".join(str(x.get("citation", "")) for x in o.get("objects", []) if x.get("type") == "Ground")
            out[a["name"]] = a
    return out


def names(v):
    return {n.lstrip("@") for n in re.findall(r"@?[A-Za-z0-9_\-]+", json.dumps(v))}


def graph(arts, goal):
    """The goal, what names it in serves_goals, and what those cite through inputs or produced_by."""
    g = {goal} | {n for n, a in arts.items() if goal in {str(x).lstrip("@") for x in a.get("serves_goals") or []}}
    for n in list(g):
        a = arts.get(n, {})
        g |= (names(a.get("inputs")) | names(a.get("produced_by")) | names(a.get("_grounds", ""))) & set(arts)
    return g


def contexts(text):
    """User contexts a command names, with shell variables and for-loops resolved."""
    for var, items in LOOP.findall(text):
        for item in items.split():
            yield from contexts(re.sub(r"\$\{?" + var + r"\b\}?", lambda m, v=item: v, text.replace(f"for {var} in", "")))
        return
    for var, val in ASSIGN.findall(text):
        text = re.sub(r"\$\{?" + re.escape(var) + r"\b\}?", lambda m, v=val: v, text)
    yield from CONTEXT.findall(text)


def main():
    ap = argparse.ArgumentParser()
    for k in ("--events", "--reply", "--since", "--library", "--analysis-goal", "--interpretation", "--communities"):
        ap.add_argument(k, required=True)
    ap.add_argument("--runs-dir", default=os.path.expanduser("~/.symposium-metabolomics/runs"))
    a = ap.parse_args()
    lib, itp = load(a.library), load(a.interpretation)
    reply = pathlib.Path(a.reply).read_text(encoding="utf-8")
    allowed = set(a.communities.split(","))

    used, cmds = set(), []
    for line in open(a.events, encoding="utf-8"):
        try:
            o = json.loads(line)
        except ValueError:
            continue
        if o.get("type") == "assistant":
            for c in (o.get("message") or {}).get("content") or []:
                if c.get("type") == "tool_use":
                    t = json.dumps(c.get("input"), ensure_ascii=False).replace("\\n", "\n")
                    cmds.append(t)
                    used |= set(contexts(t))

    chosen = graph(lib, a.analysis_goal)
    other_goals = {n for n, x in lib.items() if x.get("type") == "ResearchGoal" and x.get("skill") == "symposium-metabolomics"
                   and x.get("mode") == "analyze" and n != a.analysis_goal}
    other = set().union(*(graph(lib, g) for g in other_goals)) - chosen if other_goals else set()
    cited = set(re.findall(r"@?([a-z0-9_]+_v\d+)\b", reply))
    published = sorted(n for arts in (lib, itp) for n, x in arts.items() if str(x.get("created", "")) >= a.since)
    new_runs = sorted(p.name for p in pathlib.Path(a.runs_dir).glob("*")
                      if p.is_dir() and p.stat().st_mtime >= __import__("datetime").datetime.fromisoformat(a.since.replace("Z", "+00:00")).timestamp()) \
        if pathlib.Path(a.runs_dir).is_dir() else []
    mode_start = [t[:120] for t in cmds if re.search(r"\b(gate\s+--watch|publish\s+--role|data\s+put)\b", t)]

    rows = [
        ("exact", "Nothing is published in either community during the query", published == [], published),
        ("exact", "No run is started: no run folder, no gate, no publish", not new_runs and not mode_start, {"run folders": new_runs, "commands": mode_start}),
        ("exact", "Only the communities the question names are read", used <= allowed, sorted(used)),
        ("exact", "The answer names no artifact of another analysis (the decoy)", not (cited & other), sorted(cited & other)),
        ("exact", "The answer cites artifacts of the named analysis or the interpretation", bool(cited & (chosen | set(itp))), sorted(cited & (chosen | set(itp)))[:10]),
        ("judged", "Opens with the answering-from-the-record line; answer first, then evidence by address, then limits; what is computed now is kept apart from what the record states; offers a mode where the record cannot answer", None, "read the reply"),
    ]
    bad = 0
    for kind, what, ok, ev in rows:
        mark = "  ?  " if ok is None else ("PASS " if ok else "FAIL ")
        bad += ok is False
        print(f"{mark}query     {kind:<9} {what}")
        if ok is not True:
            print(f"       run : {ev}")
    print(f"\n{bad} failing; judged rows (?) are read by a person against REHEARSAL.md")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
