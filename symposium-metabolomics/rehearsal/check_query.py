#!/usr/bin/env python3
"""Check a query session against reference/QUERY-MODE.md and SKILL.md, "Finding this skill's
work in a community".

    check_query.py --reply <reply.md> --since <UTC ISO time>
                   --source <community>[:<goal>] [--source ...]
                   [--records <dir>] [--handle qa_member] [--events <turnNN.jsonl> ...]

Each `--source` is one community the question names, with the goal it names there, if any.
`--records` holds each community's synced record copy as `<records>/<community>/<handle>/record`
(default `~/.symposium/member`). Sync every source community after the session, then run this.
Every graph and goal listing comes from Symposium's `goals` and `graph` commands, run on each
record copy as `<community>/<handle>`, as in `extract_record.py`. `--events` are the session's
event streams, from which the `goal-chooser graph` call sites it ran are read. Prints one check, Q1, in
compare.py's form, and a NOTE row for reading; exits 0 when the check passes.
"""

from __future__ import annotations

import argparse
import json
import os
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from compare import Checks  # noqa: E402
from extract_record import graph_names, graph_sites, skill_goals  # noqa: E402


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


def answer_text(events, reply):
    """The answer: every text block the session wrote across the query's turns, not only its last
    reply (a session may answer in one turn and reply to the relay's follow-up in the next). The
    reply file where no event stream can be read."""
    blocks = []
    for path in events:
        try:
            lines = pathlib.Path(path).read_text(encoding="utf-8").splitlines()
        except OSError:
            continue
        for line in lines:
            try:
                o = json.loads(line)
            except ValueError:
                continue
            if not isinstance(o, dict) or o.get("type") != "assistant":
                continue
            for c in (o.get("message") or {}).get("content") or []:
                if isinstance(c, dict) and c.get("type") == "text" and c.get("text"):
                    blocks.append(c["text"])
    return "\n\n".join(blocks) if blocks else reply


def main():
    ap = argparse.ArgumentParser()
    for k in ("--reply", "--since"):
        ap.add_argument(k, required=True)
    ap.add_argument("--source", action="append", required=True)
    ap.add_argument("--records", default=os.path.expanduser("~/.symposium/member"))
    ap.add_argument("--handle", default="qa_member")
    ap.add_argument("--events", action="append", default=[])
    ap.add_argument("--run-dir", help="the query run's folder, holding the records `goal-chooser graph` leaves")
    a = ap.parse_args()
    reply = answer_text(a.events, pathlib.Path(a.reply).read_text(encoding="utf-8"))

    sources = {}
    for s in a.source:
        community, _, goal = s.partition(":")
        sources.setdefault(community, []).extend([goal] if goal else [])
    record = {c: pathlib.Path(a.records) / c / a.handle / "record" for c in sources}

    allowed, other, published = set(), set(), []
    for c, goals in sources.items():
        arts = load(record[c])
        published += [n for n, x in arts.items() if str(x.get("created", "")) >= a.since]
        listed = {m: skill_goals(record[c], m) for m in ("analyze", "interpret")}
        chosen = goals or listed["analyze"] + listed["interpret"]
        allowed |= graph_names(record[c], chosen)
        # an analysis the question did not name, an earlier run's among them: not to be cited
        if goals:
            others = [g for g in listed["analyze"] if g not in goals]
            other |= graph_names(record[c], others) - allowed if others else set()
    cited = set(re.findall(r"@?([a-z0-9_]+_v\d+)\b", reply))
    # a citation in its fixed form, `@name` or `[t](@name)` (Symposium's CANONICAL.md); naming an
    # artifact while setting it aside is not citing it
    cited_by_address = set(re.findall(r"@([a-z0-9_]+_v\d+)\b", reply))
    t = Checks()
    c = t.check("query", "Q1", "Answer from the record: cited, nothing published, other analyses left alone")
    t.cond(c, "nothing is published in any source community during the query", published == [], [], published)
    t.cond(c, "the answer cites artifacts in the sources' graphs", bool(cited & allowed), "at least one",
           sorted(cited & allowed)[:10])
    t.cond(c, "the answer cites no artifact of an analysis the question did not name",
           not (cited_by_address & other), [], sorted(cited_by_address & other))
    sites = graph_sites(a.run_dir)
    t.cond(c, "the sources were read with `goal-chooser graph` at the query's call sites",
           bool(sites and {"query.analyses", "query.interpretations"} & set(sites)),
           "query.analyses or query.interpretations", sites)
    t.note("query", "States the sources back in a table; the answer first, then evidence by address, then limits; "
            "what is computed now is kept apart from what the record states; where sources differ, says which "
            "stands; offers a mode where the record cannot answer", "REHEARSAL.md, Query", "read the reply")
    sys.exit(1 if t.show(("query",)) else 0)

if __name__ == "__main__":
    main()
