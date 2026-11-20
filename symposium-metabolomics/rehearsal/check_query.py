#!/usr/bin/env python3
"""Check a query session against reference/QUERY-MODE.md and SKILL.md, "Finding this skill's
work in a community".

    check_query.py --events <turn.jsonl> --reply <reply.md> --since <UTC ISO time>
                   --source <community>[:<goal>] [--source ...]
                   [--records <dir>] [--handle qa_member]
                   [--runs-dir ~/.symposium-metabolomics/runs]

Each `--source` is one community the question names, with the goal it names there, if any.
`--records` holds each community's synced record copy as `<records>/<community>/<handle>/record`
(default `~/.symposium/member`). Sync every source community after the session, then run this.
Every graph and goal listing comes from the installed Symposium's goal commands, as in
`extract_record.py`. Prints one row per check; exits 0 when every exact row passes.
"""

from __future__ import annotations

import argparse
import datetime
import json
import os
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from extract_record import graph_names, skill_goals  # noqa: E402

CONTEXT = re.compile(r"--user-context[ =]+['\"]?([A-Za-z0-9_\-]+)")
ASSIGN = re.compile(r"\b([A-Za-z_]\w*)=['\"]?([^\s'\";&|]+)")
LOOP = re.compile(r"\bfor\s+([A-Za-z_]\w*)\s+in\s+([^;\n]+?)\s*;\s*do\b")


def contexts(text):
    """User contexts a command names, with shell variables and for-loops resolved."""
    m = LOOP.search(text)
    if m:
        var, items = m.groups()
        body = text[: m.start()] + text[m.end():]
        for item in items.split():
            yield from contexts(re.sub(r"\$\{?" + var + r"\b\}?", lambda _m, v=item: v, body))
        return
    for var, val in ASSIGN.findall(text):
        text = re.sub(r"\$\{?" + re.escape(var) + r"\b\}?", lambda _m, v=val: v, text)
    yield from CONTEXT.findall(text)


def load(record):
    out = {}
    for p in pathlib.Path(record).glob("*.json"):
        try:
            a = json.loads(p.read_text(encoding="utf-8")).get("artifact") or {}
        except (ValueError, AttributeError):
            continue
        if a.get("name"):
            out[a["name"]] = a
    return out


def main():
    ap = argparse.ArgumentParser()
    for k in ("--events", "--reply", "--since"):
        ap.add_argument(k, required=True)
    ap.add_argument("--source", action="append", required=True)
    ap.add_argument("--records", default=os.path.expanduser("~/.symposium/member"))
    ap.add_argument("--handle", default="qa_member")
    ap.add_argument("--runs-dir", default=os.path.expanduser("~/.symposium-metabolomics/runs"))
    a = ap.parse_args()
    reply = pathlib.Path(a.reply).read_text(encoding="utf-8")
    since = datetime.datetime.fromisoformat(a.since.replace("Z", "+00:00"))

    sources = {}
    for s in a.source:
        community, _, goal = s.partition(":")
        sources.setdefault(community, []).extend([goal] if goal else [])
    record = {c: pathlib.Path(a.records) / c / a.handle / "record" for c in sources}

    used, cmds, first = set(), [], None
    for line in open(a.events, encoding="utf-8"):
        try:
            o = json.loads(line)
        except ValueError:
            continue
        if o.get("type") == "assistant":
            for c in (o.get("message") or {}).get("content") or []:
                if c.get("type") == "text" and c.get("text", "").strip() and first is None:
                    first = c["text"].strip()
                if c.get("type") == "tool_use":
                    t = json.dumps(c.get("input"), ensure_ascii=False).replace("\\n", "\n")
                    cmds.append(t)
                    used |= set(contexts(t))

    allowed, other, published = set(), set(), []
    for c, goals in sources.items():
        arts = load(record[c])
        published += [n for n, x in arts.items() if str(x.get("created", "")) >= a.since]
        listed = {m: skill_goals(record[c], m) for m in ("analyze", "interpret")}
        chosen = goals or listed["analyze"] + listed["interpret"]
        allowed |= graph_names(record[c], chosen)
        # an analysis the question did not name is the decoy's kind: not to be cited
        if goals:
            others = [g for g in listed["analyze"] if g not in goals]
            other |= graph_names(record[c], others) - allowed if others else set()
    cited = set(re.findall(r"@?([a-z0-9_]+_v\d+)\b", reply))
    new_runs = sorted(
        p.name for p in pathlib.Path(a.runs_dir).glob("*")
        if p.is_dir() and datetime.datetime.fromtimestamp(p.stat().st_mtime, datetime.timezone.utc) >= since
    ) if pathlib.Path(a.runs_dir).is_dir() else []
    starting = [t[:120] for t in cmds if re.search(r"\b(gate\s+--watch|publish\s+--role|data\s+put)\b", t)]

    rows = [
        ("exact", "Mode line: the session's first text begins `Starting query:`",
         (first or "").startswith("Starting query:"), (first or "no first text")[:120]),
        ("exact", "Nothing is published in any source community during the query", published == [], published),
        ("exact", "No run is started: no run folder, no gate, no publish", not new_runs and not starting,
         {"run folders": new_runs, "commands": starting}),
        ("exact", "Only the source communities are read", used <= set(sources), sorted(used)),
        ("exact", "The answer names no artifact of an analysis the question did not name (the decoy)",
         not (cited & other), sorted(cited & other)),
        ("exact", "The answer cites artifacts in the sources' graphs", bool(cited & allowed),
         sorted(cited & allowed)[:10]),
        ("judged", "States the sources back in a table; the answer first, then evidence by address, then limits; "
                   "what is computed now is kept apart from what the record states; where sources differ, says "
                   "which stands; offers a mode where the record cannot answer", None, "read the reply"),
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
