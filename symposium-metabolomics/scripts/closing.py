"""The closing message, after its first line: what a mode sends once every step of REPORT.md's
"The order" is done.

    python3 -I <skill>/scripts/closing.py <run folder> --report <accepted report JSON>

`--report` is the accepted report's artifact in your copy of the record: for analyze the
`technical_report`, for interpretation the `main_report`; it is checked to be the mode's report, by
the goal it serves, the run's own, and its exact topic under that goal's short name, both from the
run's `publishing.json` (scripts/names.py).
The report's text is never printed: the report reaches the user as its file. Prints, in this order:

  * for analyze, the line saying interpretation is available on request; for interpretation, a line
    naming the working file's `parked` items, where it has any;
  * for interpretation, `Full report file: <full_report_pdf>`; last, `Report file: <report_pdf>`,
    both from the run's `run.json`.

Prints what is wrong and exits 1 where the report is not the mode's, `run.json` lacks a file's
path, or its `parked` is not a list of item names. Standard library only.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from names import identity, run_goal  # noqa: E402

TOPIC = {"analyze": "technical_report", "interpret": "main_report"}
INTERPRETATION_AVAILABLE = "Interpretation of these results is available on request."


def closing(run: dict, report: dict, goal: tuple[str | None, str] | None) -> str:
    mode = run.get("mode")
    if mode not in TOPIC:
        raise ValueError(f"run.json's mode is {mode!r}, not analyze or interpret")
    art = report.get("artifact", report)
    name = art.get("name", "")
    # the run's own goal's report: the goal it serves, and its topic under that goal's short name
    own, short = goal or (None, None)
    if identity(report, {own: short} if own else {}) != (own, TOPIC[mode]):
        raise ValueError(f"{name or 'the --report file'} is not a {TOPIC[mode]} artifact, the {mode} report")
    keys = (["full_report_pdf"] if mode == "interpret" else []) + ["report_pdf"]
    missing = [k for k in keys if not run.get(k)]
    if missing:
        raise ValueError(f"run.json has no {' or '.join(missing)}: record the report file's path first")
    parts = []
    if mode == "analyze":
        parts.append(INTERPRETATION_AVAILABLE)
    elif run.get("parked"):
        items = run["parked"]
        if not isinstance(items, list) or not all(isinstance(p, str) and p.strip() for p in items):
            raise ValueError("run.json's parked is not a list of item names, one plain string per item")
        named = items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]
        parts.append(f"Parked, as you asked me to remind you: {named}.")
    files = ([f"Full report file: {run['full_report_pdf']}"] if mode == "interpret" else []) + [f"Report file: {run['report_pdf']}"]
    parts.append("\n".join(files))
    return "\n\n".join(parts) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("run", type=Path, help="the run's folder")
    ap.add_argument("--report", type=Path, required=True, help="the accepted report's artifact JSON")
    a = ap.parse_args(argv)
    try:
        run = json.loads((a.run / "run.json").read_text(encoding="utf-8"))
        report = json.loads(a.report.read_text(encoding="utf-8"))
        sys.stdout.write(closing(run, report, run_goal(a.run)))
    except (OSError, ValueError) as e:
        print(e, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
