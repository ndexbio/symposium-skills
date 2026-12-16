"""Is the pattern scan whole? Checks the scan's two tables and its two records before the pattern
checkpoint is shown.

    python3 -I <skill>/scripts/check_scan.py <run folder>

Reads `patterns.csv`, `pattern_members.csv`, `class_levels.csv` and `study_search.csv` in the run
folder, and checks them against reference/INTERPRET.md, where every name it checks is read from:

  * both tables exist, with every column "Phase 1 — Emerging Patterns Checkpoint" lists for them;
  * each row's `level` is `none` or one of the levels "Multi-Level Class Analysis" lists;
  * each row at "Individual features" has a `tier` that is one of the single-feature tiers
    "Evidence Tiers Beyond FDR" gives; any other row whose `level` is not `none` has one of its
    pattern tiers, and `self_contained_p` and `competitive_p` that are both numbers from 0 to 1, or
    both empty where `members` is below 3;
  * `class_levels.csv` ("Multi-Level Class Analysis") exists, with a row for each sub-class level
    of each class whose Broad class pattern has one of the first two pattern tiers; a `tested` row
    has a definition and names patterns of patterns.csv at its level whose members are within the
    class's set; a `not applicable` row has a reason;
  * `study_search.csv` ("Literature Interrogation") exists, with a row for each route that section
    lists; each row has a query and a result (an identifier, or `none`), or a reason where the
    query is `not available`.

Names are compared with case and spacing aside, and nothing else. It checks that each record is
there and well formed, never what it holds: it does not judge which levels apply to a class, what
a search found, nor whether the set tests were computed as that section sets out.

Prints `complete`, exit 0; or each fault, one per line, naming the section that sets its rule,
exit 1. Standard library only.
"""

from __future__ import annotations

import argparse
import csv
import re
import sys
from pathlib import Path

REFERENCE = Path(__file__).resolve().parent.parent / "reference"

SCAN = "Phase 1 — Emerging Patterns Checkpoint"
LEVELS = "Multi-Level Class Analysis"
TIERS = "Evidence Tiers Beyond FDR"
LITERATURE = "Literature Interrogation"
SUBLEVELS = 3  # the sub-class levels: the 2nd to 4th levels "Multi-Level Class Analysis" lists


def section(interpret_md: str, title: str) -> str:
    """The top-level section of INTERPRET.md whose heading ends in `title`, to the next one."""
    m = re.search(rf"(?m)^# [^\n]*{re.escape(title)}[^\n]*$", interpret_md)
    if not m:
        raise ValueError(f'INTERPRET.md has no section "{title}"')
    rest = interpret_md[m.end():]
    nxt = re.search(r"(?m)^# ", rest)
    return rest[: nxt.start()] if nxt else rest


def name(v) -> str:
    """A name in canonical form: case and spacing aside."""
    return " ".join(str(v or "").split()).lower()


def columns(interpret_md: str) -> dict[str, list[str]]:
    """The two tables' columns, as "Write the scan's tables as it is made" lists them."""
    text = section(interpret_md, SCAN).split("**Write the scan's tables as it is made.**", 1)[1]
    text = text.split("\n\n", 1)[0]
    while re.search(r"\([^()]*\)", text):  # what each column means, in parentheses, is not a column
        text = re.sub(r"\([^()]*\)", "", text)
    patterns = text.split("`patterns.csv`", 1)[1].split("`pattern_members.csv`", 1)
    members = patterns[1].split(".", 1)[0]
    return {"patterns.csv": re.findall(r"`([a-z0-9_]+)`", patterns[0]),
            "pattern_members.csv": re.findall(r"`([a-z0-9_]+)`", members)}


def levels(interpret_md: str) -> list[str]:
    """The levels "Multi-Level Class Analysis" lists, by their names."""
    text = section(interpret_md, LEVELS)
    return re.findall(r"(?m)^\d+\.\s+\*\*(.+?)\*\*", text)


def tiers(interpret_md: str, table: str = "For a pattern") -> list[str]:
    """The tiers "Evidence Tiers Beyond FDR" gives in one of its tables ("For a pattern", or "For a
    single feature"): the first cell of each of its rows."""
    text = section(interpret_md, TIERS).split(f"**{table}**", 1)[1]
    rows = []
    for line in text.splitlines()[1:]:
        if rows and not line.startswith("|"):
            break
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if line.startswith("|") and cells[0] not in ("Tier",) and not cells[0].startswith(":"):
            rows.append(cells[0])
    return rows


def p_value(v) -> float | None:
    try:
        x = float(str(v).strip())
    except ValueError:
        return None
    return x if 0 <= x <= 1 else None


def check(run: Path, interpret_md: str) -> list[str]:
    faults: list[str] = []
    cols = columns(interpret_md)
    tables: dict[str, list[dict]] = {}
    for table, wanted in cols.items():
        path = run / table
        if not path.is_file():
            faults.append(f'{table}: not in the run folder ("{SCAN}", "Write the scan\'s tables as it is made")')
            continue
        with path.open(newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            have = {name(c) for c in reader.fieldnames or []}
            rows = [{name(k): v for k, v in r.items()} for r in reader]
        lacking = [c for c in wanted if name(c) not in have]
        if lacking:
            faults.append(f"{table}: lacks the columns {', '.join(lacking)} (\"{SCAN}\")")
        tables[table] = rows
    allowed_levels = {name(x) for x in levels(interpret_md)}
    allowed_tiers = {name(x) for x in tiers(interpret_md)}
    feature_tiers = tiers(interpret_md, "For a single feature")
    feature_level = name(levels(interpret_md)[-1])
    for r in tables.get("patterns.csv", []):
        pid = (r.get("pattern_id") or "").strip() or "a row with no pattern_id"
        level = name(r.get("level"))
        if level == "none":
            continue
        if level not in allowed_levels:
            faults.append(f'{pid}: level "{r.get("level")}" is not `none` or one of the levels "{LEVELS}" lists: '
                          + "; ".join(levels(interpret_md)))
        if level == feature_level:
            if name(r.get("tier")) not in {name(x) for x in feature_tiers}:
                faults.append(f'{pid}: tier "{r.get("tier")}" is not one of the single-feature tiers "{TIERS}" '
                              "gives: " + "; ".join(feature_tiers))
            continue
        if name(r.get("tier")) not in allowed_tiers:
            faults.append(f'{pid}: tier "{r.get("tier")}" is not one of the pattern tiers "{TIERS}" gives: '
                          + "; ".join(tiers(interpret_md)))
        ps = [r.get("self_contained_p"), r.get("competitive_p")]
        empty = [not str(p or "").strip() for p in ps]
        try:
            few = int(float(str(r.get("members") or "").strip())) < 3
        except ValueError:
            few = False
        if all(empty) and few:
            continue
        if not all(p_value(p) is not None for p in ps):
            faults.append(f'{pid}: self_contained_p "{ps[0] or ""}" and competitive_p "{ps[1] or ""}" are not both '
                          f'p values from 0 to 1, from both set tests of "{TIERS}" (both are left empty only for a '
                          f"set of fewer than 3 testable members)")
    return faults


def routes(interpret_md: str) -> list[str]:
    """The routes "Literature Interrogation" lists for the search for the study's own publications."""
    text = section(interpret_md, LITERATURE).split("**Search first for the study's own publications**", 1)[1]
    text = text.split("Use web search", 1)[0]
    return re.findall(r"(?m)^\d+\.\s+\*\*(.+?)\*\*", text)


def read(path: Path) -> list[dict] | None:
    """A CSV's rows, names in canonical form and values stripped; None where the file is not there."""
    if not path.is_file():
        return None
    with path.open(newline="", encoding="utf-8") as f:
        return [{name(k): (v or "").strip() for k, v in r.items()} for r in csv.DictReader(f)]


def record_faults(run: Path, interpret_md: str) -> list[str]:
    """The faults of the two records: `class_levels.csv` and `study_search.csv`."""
    faults: list[str] = []
    pats = {r.get("pattern_id", ""): r for r in (read(run / "patterns.csv") or [])}
    members: dict[str, set] = {}
    for r in read(run / "pattern_members.csv") or []:
        members.setdefault(r.get("pattern_id", ""), set()).add(r.get("row_id", ""))
    lv = levels(interpret_md)
    sub = lv[1:1 + SUBLEVELS]
    signal = {name(t) for t in tiers(interpret_md)[:2]}
    rows = read(run / "class_levels.csv")
    if rows is None:
        faults.append(f'class_levels.csv: not in the run folder ("{LEVELS}", "Write the pre-specification as it is made")')
        rows = []
    seen = {(r.get("class_pattern", ""), name(r.get("level"))) for r in rows}
    for pid, p in pats.items():
        if name(p.get("level")) == name(lv[0]) and name(p.get("tier")) in signal:
            for level in sub:
                if (pid, name(level)) not in seen:
                    faults.append(f'class_levels.csv: {pid} ({p.get("title")}, {p.get("tier")}) has no row for '
                                  f'"{level}" ("{LEVELS}")')
    for r in rows:
        cp, level, status = r.get("class_pattern", ""), r.get("level", ""), name(r.get("status"))
        tag = f'class_levels.csv: {r.get("class") or cp}, "{level}"'
        if name(level) not in {name(x) for x in sub}:
            faults.append(f'{tag}: the level is not one of {"; ".join(sub)} ("{LEVELS}")')
            continue
        if status == "not applicable":
            if not r.get("reason"):
                faults.append(f'{tag}: not applicable without a reason ("{LEVELS}")')
        elif status == "tested":
            if not r.get("definition"):
                faults.append(f'{tag}: tested without a definition ("{LEVELS}")')
            ids = [x.strip() for x in r.get("pattern_ids", "").split(";") if x.strip()]
            if not ids:
                faults.append(f'{tag}: tested with no pattern_ids ("{LEVELS}")')
            for i in ids:
                if i not in pats:
                    faults.append(f"{tag}: pattern {i} is not in patterns.csv")
                elif name(pats[i].get("level")) != name(level):
                    faults.append(f'{tag}: pattern {i} is at level "{pats[i].get("level")}", not this one')
                elif cp in members and not members.get(i, set()) <= members[cp]:
                    faults.append(f"{tag}: pattern {i} has members outside its class's set {cp}")
        else:
            faults.append(f'{tag}: status "{r.get("status")}" is not tested or not applicable ("{LEVELS}")')
    found = read(run / "study_search.csv")
    if found is None:
        faults.append(f'study_search.csv: not in the run folder ("{LITERATURE}")')
        found = []
    for route in routes(interpret_md):
        got = [r for r in found if name(r.get("route")) == name(route)]
        if not got:
            faults.append(f'study_search.csv: no row for the route "{route}" ("{LITERATURE}")')
        for r in got:
            if name(r.get("query")) in ("", "not available"):
                if not r.get("reason"):
                    faults.append(f'study_search.csv: "{route}" has no query and no reason ("{LITERATURE}")')
            elif not r.get("result"):
                faults.append(f'study_search.csv: "{route}" has no result (an identifier, or none) ("{LITERATURE}")')
    return faults


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("run", type=Path, help="the run's folder")
    a = ap.parse_args(argv)
    interpret_md = (REFERENCE / "INTERPRET.md").read_text(encoding="utf-8")
    faults = check(a.run, interpret_md) + record_faults(a.run, interpret_md)
    if faults:
        print("\n".join(faults))
        return 1
    print("complete")
    return 0


if __name__ == "__main__":
    sys.exit(main())
