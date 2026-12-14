"""Is the analysis whole? Checks the artifacts an analyze run has written, before its draft report.

    python3 -I <skill>/scripts/check_stages.py <run folder>

Reads every artifact JSON in `<run folder>/artifacts/`, each found by its exact topic under the
goal short name in `<run folder>/publishing.json` (scripts/names.py), and checks it against the stage table of
reference/RECORD.md: each input its Imports table marks *always*, as an import with topic
`input_<key>`; and ("Stages") for each stage, an Analysis with topic `analysis_<stage>` and its
Data with topic `data_<stage>`, holding each table the row names (as a property and its `<table>_csv`
Content, or, where publishing moved it to a file, a `<table>_download` Content: Symposium's
reference/SIZING.md) and each file (a `<file>_download` Content). Each Analysis's `procedure` names the section of
reference/ANALYZE.md it carried out, as `ANALYZE.md, "<heading>"`, with a heading that is there.
Every block of ANALYZE.md's "What Each Stage Records" is held, as written, in the `procedure` of
one of the run's Analyses, with each key the block lists: the line `<block>:` and its indented
`<key>: <value>` lines, read whatever the case, spelling, indentation or code fence. A stage or
input the approved reuse table reuses is in `artifacts/` as its link-back copy, under its own
topic (reference/ANALYZE-MODE.md, "Reuse"), and is checked as any other, but for `dataset` and
`experimental_design`, which count only where an Analysis the run carried out itself holds them:
a copy's describe its source. It also checks the fields of `<run folder>/run.json` that SKILL.md ("The
run, and its working file") fixes by name and type: `mode` is `analyze`, `task` is
`{"id", "host"}` with both strings, `question` a string, and `reuse` exactly `none` or `goals`
(trimmed, case aside).

Prints `complete`, exit 0; or each thing missing, one per line, exit 1. Standard library only.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from names import run_goal, topic, version  # noqa: E402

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


def record_key(k) -> str:
    """A decision-record key in canonical form: lowercase, letters and digits only, the
    -ise/-isation spellings read as -ize/-ization."""
    k = re.sub(r"is(ation|ations|e|ed|es|ing)\b", r"iz\1", str(k or "").lower())
    return re.sub(r"[^a-z0-9]", "", k)


#: a line of a decision record: its indentation, its key, its value
RECORD_LINE = re.compile(r"^(\s*)([A-Za-z][\w -]*?)\s*:\s*(.*?)\s*(#.*)?$")


def stage_blocks(analyze_md: str) -> dict[str, list[str]]:
    """ANALYZE.md's "What Each Stage Records": each block of its YAML, in canonical form -> the
    keys it lists, in canonical form."""
    lines = analyze_md.splitlines()
    start = next(i for i, line in enumerate(lines)
                 if re.match(r"#{1,6}\s+.*What Each Stage Records\s*$", line))
    begin = next(i for i in range(start, len(lines)) if lines[i].strip().startswith("```yaml"))
    blocks: dict[str, list[str]] = {}
    current = None
    for line in lines[begin + 1:]:
        if line.strip().startswith("```"):
            break
        m = RECORD_LINE.match(line)
        if not m:
            continue
        if not m.group(1):
            current = record_key(m.group(2))
            blocks[current] = []
        elif current is not None:
            blocks[current].append(record_key(m.group(2)))
    return blocks


def procedure_blocks(procedure: str) -> dict[str, set[str]]:
    """The decision-record blocks a `procedure` holds: block -> the keys under it, both in
    canonical form. A block is a line `<block>:` with nothing after it, at no indentation, and the
    indented `<key>: <value>` lines under it; a code fence is read through, a blank line or an
    indented line of another shape stays in the block, and the next unindented line ends it."""
    blocks: dict[str, set[str]] = {}
    current = None
    for line in str(procedure or "").splitlines():
        if line.strip().startswith("```") or not line.strip():
            continue
        m = RECORD_LINE.match(line)
        indented = line[:1].isspace()
        if not indented:
            current = None
            if m and not m.group(3):
                current = record_key(m.group(2))
                blocks.setdefault(current, set())
            continue
        if current is not None and m:
            blocks[current].add(record_key(m.group(2)))
    return blocks


#: the blocks the run states once, in the first Analysis it carries out itself: a link-back copy's
#: describe its source (ANALYZE.md, "What Each Stage Records")
RUN_OWN = tuple(record_key(b) for b in ("dataset", "experimental_design"))


def is_copy(artifact: dict) -> bool:
    """A link-back copy of a reused import or stage (ANALYZE-MODE.md, "Reuse"): it carries a
    `download` Content, not groundable, at an artifact's data-server location (RECORD.md,
    "Pointers")."""
    return any(o.get("type") == "Content" and o.get("name") == "download" and o.get("groundable") is False
               and re.search(r"/v1/communities/[^/]+/artifacts/[^/]+/?$", str(o.get("location") or ""))
               for o in artifact.get("objects", []))


def block_faults(artifacts: list[dict], blocks: dict[str, list[str]]) -> list[str]:
    """Each block of "What Each Stage Records" no Analysis of the run holds, and each key missing
    from a block one holds; `dataset` and `experimental_design` only as an Analysis the run carried
    out itself holds them, never a link-back copy."""
    held: dict[str, set[str]] = {}
    copied: set[str] = set()
    for a in artifacts:
        if a.get("artifact", {}).get("type") != "Analysis":
            continue
        for block, keys in procedure_blocks(a["artifact"].get("procedure") or "").items():
            if block in RUN_OWN and is_copy(a):
                copied.add(block)
                continue
            held.setdefault(block, set()).update(keys)
    faults = []
    for block, keys in blocks.items():
        if block not in held and block in copied:
            faults.append(f'{block}: only a link-back copy holds this block, and it describes its source; '
                          'the run states it in the first Analysis it carries out itself (ANALYZE.md, '
                          '"What Each Stage Records")')
            continue
        if block not in held:
            faults.append(f'{block}: no Analysis\'s procedure holds this block of ANALYZE.md, '
                          '"What Each Stage Records", as written')
            continue
        lacking = [k for k in keys if k not in held[block]]
        if lacking:
            faults.append(f"{block}: the block lacks {', '.join(lacking)} (ANALYZE.md, \"What Each "
                          "Stage Records\": a field that does not apply says so and why)")
    return faults


def by_topic(artifacts: list[dict], wanted: str, short: str | None) -> dict | None:
    """The latest version of the artifact whose topic is exactly `wanted` (scripts/names.py)."""
    names = [a.get("artifact", {}).get("name", "") for a in artifacts]
    hits = [(version(n), a) for n, a in zip(names, artifacts) if topic(n, short) == wanted]
    return max(hits, key=lambda h: h[0])[1] if hits else None


REUSE = ("none", "goals")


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


def check(run: Path) -> list[str]:
    record_md = (REFERENCE / "RECORD.md").read_text(encoding="utf-8")
    stages = stage_table(record_md)
    conditional = conditional_tables(record_md)
    analyze_md = (REFERENCE / "ANALYZE.md").read_text(encoding="utf-8")
    titles = headings(analyze_md)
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
    goal = run_goal(run)
    short = goal[1] if goal else None
    if short is None:
        missing.append("publishing.json: no goal_short_name_default, the goal short name every "
                       "artifact's name holds (RECORD.md, \"Names\")")
    missing += [f"input_{key}: the import of an input every analysis imports"
               for key in always_imports(record_md)
               if not by_topic(artifacts, f"input_{key}", short)]
    for stage, (tables, files) in stages.items():
        analysis = by_topic(artifacts, f"analysis_{stage}", short)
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
        data = by_topic(artifacts, f"data_{stage}", short)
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
    missing += block_faults(artifacts, stage_blocks(analyze_md))
    return missing


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("run", type=Path, help="the run's folder")
    a = ap.parse_args(argv)
    missing = check(a.run)
    if missing:
        print("\n".join(missing))
        return 1
    print("complete")
    return 0


if __name__ == "__main__":
    sys.exit(main())
