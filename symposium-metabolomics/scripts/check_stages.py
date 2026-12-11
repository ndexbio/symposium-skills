"""Is the analysis whole? Checks the artifacts an analyze run has written, before its draft report.

    python3 -I <skill>/scripts/check_stages.py <run folder> [--reused <stage> ...]

Reads every artifact JSON in `<run folder>/artifacts/` and checks it against the stage table of
reference/RECORD.md: each input its Imports table marks *always*, as an import with topic
`input_<key>`; and ("Stages") for each stage, an Analysis with topic `analysis_<stage>` and its
Data with topic `data_<stage>`, holding each table the row names (as a property and its `<table>_csv`
Content, or, where publishing moved it to a file, a `<table>_download` Content: Symposium's
reference/SIZING.md) and each file (a `<file>_download` Content). Each Analysis's `procedure` names the section of
reference/ANALYZE.md it carried out, as `ANALYZE.md, "<heading>"`, with a heading that is there.
A stage or input the approved reuse table reuses is named with --reused (`<stage>`, `input_<key>`)
and is not looked for. It also checks the fields of `<run folder>/run.json` that SKILL.md ("The
run, and its working file") fixes by name and type: `mode` is `analyze`, `task` is
`{"id", "host"}` with both strings, `question` a string, and `reuse` exactly `none`, `communities`
or `goals` (trimmed, case aside).

Prints `complete`, exit 0; or each thing missing, one per line, exit 1. Standard library only.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

REFERENCE = Path(__file__).resolve().parent.parent / "reference"


def stage_table(record_md: str) -> dict[str, tuple[list[str], list[str]]]:
    """RECORD.md's "Stages" table: stage -> (tables, files). A follow-up row (`followup_<key>`) is
    one per follow-up the user approved, so it is not required."""
    stages: dict[str, tuple[list[str], list[str]]] = {}
    section = record_md.split("### Stages", 1)[1]
    for line in section.splitlines():
        if stages and not line.startswith("|"):
            break
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) != 3 or not cells[0].startswith("`") or "<" in cells[0]:
            continue
        stage = cells[0].strip("`")
        tables: list[str] = []
        files: list[str] = []
        for part in cells[2].split(";"):
            part = re.sub(r"\([^)]*\)", "", part).strip()
            names = re.findall(r"`([^`]+)`", part)
            (files if part.startswith("file") else tables).extend(names)
        stages[stage] = (tables, files)
    return stages


#: the condition RECORD.md's "Stages" table writes beside a table the batch stage holds only where
#: the run has run order and batch, and the batch check's status where it has not (ANALYZE.md,
#: "Inputs" of the batch correction)
WHERE_BATCH = "where run order and batch exist"
NO_BATCH = "no injection order or batch information"


def conditional_tables(record_md: str) -> dict[str, set[str]]:
    """The tables RECORD.md's "Stages" table marks "(where run order and batch exist)": stage ->
    those tables."""
    out: dict[str, set[str]] = {}
    section = record_md.split("### Stages", 1)[1]
    for line in section.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) != 3 or not cells[0].startswith("`") or "<" in cells[0]:
            continue
        for part in cells[2].split(";"):
            if WHERE_BATCH in part:
                out.setdefault(cells[0].strip("`"), set()).update(re.findall(r"`([^`]+)`", part))
    return out


def has_no_batch(data: dict) -> bool:
    """Whether the batch stage's `check_summary` states the run has no run order or batch: its
    `status` row says so."""
    text = data.get("artifact", {}).get("check_summary")
    if not isinstance(text, str):
        return False
    for line in text.splitlines()[1:]:
        item, _, value = line.partition(",")
        if item.strip().strip('"').lower() == "status" and NO_BATCH in value.lower():
            return True
    return False


def always_imports(record_md: str) -> list[str]:
    """RECORD.md's "Imports" table: the keys of the inputs marked *always*."""
    section = record_md.split("### Imports", 1)[1].split("\n### ", 1)[0]
    return [m.group(1) for line in section.splitlines()
            if (m := re.match(r"\|\s*`([a-z_]+)`\s*\|.*\*always\*", line))]


def headings(analyze_md: str) -> set[str]:
    """ANALYZE.md's headings, as written, without their leading marks."""
    found, fenced = set(), False
    for line in analyze_md.splitlines():
        if line.lstrip().startswith("`" * 3):
            fenced = not fenced
            continue
        m = None if fenced else re.match(r"#{1,6}\s+(.*?)\s*$", line)
        if m:
            found.add(m.group(1).replace("\\", ""))
    return found


def by_topic(artifacts: list[dict], topic: str) -> dict | None:
    """The latest version of the artifact whose name ends in `_<topic>_v<N>`."""
    pat = re.compile(r".*_" + re.escape(topic) + r"_v(\d+)$")
    hits = [(int(m.group(1)), a) for a in artifacts if (m := pat.match(a.get("artifact", {}).get("name", "")))]
    return max(hits, key=lambda h: h[0])[1] if hits else None


REUSE = ("none", "communities", "goals")


def canon(value) -> str | None:
    return value.strip().lower() if isinstance(value, str) else None


def run_json_faults(run: Path) -> list[str]:
    """The fields SKILL.md fixes in run.json, each missing or of the wrong type named."""
    try:
        rj = json.loads((run / "run.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        return [f"run.json: not readable JSON ({e})"]
    if not isinstance(rj, dict):
        return ["run.json: not a JSON object"]
    faults = []
    if canon(rj.get("mode")) != "analyze":
        faults.append(f"run.json mode: {rj.get('mode')!r}, not \"analyze\"")
    task = rj.get("task")
    if not (isinstance(task, dict) and all(isinstance(task.get(k), str) and task[k].strip()
                                           for k in ("id", "host"))):
        faults.append(f'run.json task: {task!r}, not {{"id": "<task ID>", "host": "<host>"}}')
    if not (isinstance(rj.get("question"), str) and rj["question"].strip()):
        faults.append("run.json question: missing, or not the question as a string")
    if canon(rj.get("reuse")) not in REUSE:
        faults.append(f"run.json reuse: {rj.get('reuse')!r}, not exactly one of "
                      + ", ".join(f'"{r}"' for r in REUSE)
                      + "; what analyze.reuse captured stays in its response file")
    return faults


def check(run: Path, reused: set[str]) -> list[str]:
    record_md = (REFERENCE / "RECORD.md").read_text(encoding="utf-8")
    stages = stage_table(record_md)
    conditional = conditional_tables(record_md)
    titles = headings((REFERENCE / "ANALYZE.md").read_text(encoding="utf-8"))
    folder = run / "artifacts"
    if not folder.is_dir():
        return [f"no artifacts/ folder in {run}: each stage writes what it publishes there"]
    artifacts = []
    for f in sorted(folder.glob("*.json")):
        try:
            artifacts.append(json.loads(f.read_text(encoding="utf-8")))
        except (OSError, ValueError) as e:
            return [f"{f.name} is not readable JSON: {e}"]
    missing = run_json_faults(run)
    missing += [f"input_{key}: the import of an input every analysis imports"
               for key in always_imports(record_md)
               if f"input_{key}" not in reused and not by_topic(artifacts, f"input_{key}")]
    for stage, (tables, files) in stages.items():
        if stage in reused:
            continue
        analysis = by_topic(artifacts, f"analysis_{stage}")
        if not analysis:
            missing.append(f"analysis_{stage}: the stage's Analysis")
        else:
            procedure = analysis["artifact"].get("procedure") or ""
            cited = re.findall(r'ANALYZE\.md, "([^"]+)"', procedure)
            if not cited:
                missing.append(f'analysis_{stage}: its procedure names no section, as ANALYZE.md, "<heading>"')
            for title in cited:
                if title not in titles:
                    missing.append(f'analysis_{stage}: its procedure names a section ANALYZE.md does not have: "{title}"')
        data = by_topic(artifacts, f"data_{stage}")
        if not data:
            missing.append(f"data_{stage}: the stage's output")
            continue
        contents = {o.get("name") for o in data.get("objects", []) if o.get("type") == "Content"}
        for t in tables:
            if t in conditional.get(stage, ()) and has_no_batch(data):
                continue  # held only where the run has run order and batch
            if f"{t}_download" in contents:
                continue  # moved to a file when published
            if t not in data["artifact"]:
                missing.append(f"data_{stage}.{t}: the table, as a property")
            if f"{t}_csv" not in contents:
                missing.append(f"data_{stage}.{t}_csv: the table's Content")
        for fl in files:
            if f"{fl}_download" not in contents:
                missing.append(f"data_{stage}.{fl}_download: the file's Content")
    return missing


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("run", type=Path, help="the run's folder")
    ap.add_argument("--reused", nargs="*", default=[],
                    help="stages (<stage>) and inputs (input_<key>) the approved reuse table reuses")
    a = ap.parse_args(argv)
    missing = check(a.run, set(a.reused))
    if missing:
        print("\n".join(missing))
        return 1
    print("complete")
    return 0


if __name__ == "__main__":
    sys.exit(main())
