"""The rehearsal's reading of a run's folder: `extract_record.run_state` and the rows
`compare.run_state_rows` prints, on a run folder built here — a valid one, and one with every
fault the rows look for. The goal-chooser files and `publishing.json` are checked with the
installed Symposium skill's own checker (`SYMPOSIUM_SKILL`, default `~/.claude/skills/symposium`).

    python3 rehearsal/test_rehearsal.py

Standard library only; exits 0 when every case passes.
"""

import json
import pathlib
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import compare  # noqa: E402
import re  # noqa: E402

from extract_record import CALL_SITES, chooser_captures, conclusion, run_state  # noqa: E402

RUN = {
    "short_name": "ibd_surgery_metabolome",
    "created": "20261123T120000Z",
    "status": "closed",
    "finished": True,
    "last_active": "20261123T130000Z",
    "retain_unfinished_days": 14,
    "retain_finished_days": 21,
    "mode": "analyze",
}
PUBLISHING = {
    "skill": "symposium-metabolomics",
    "community": "ibd_library",
    "goal_name_property": "short_name",
    "goal_short_name_default": "ibd_surgery_metabolome",
    "gate_handle": "qa_gate",
    "gate_elsewhere": False,
    "published_goal_name": "qa_member_principal_ibd_surgery_metabolome_goal_v1",
    "finished": True,
    "active_step": "finished",
}
REQUEST = {
    "call_site": "analyze.output",
    "purpose": "the library community the analysis publishes to",
    "skill": "symposium-metabolomics",
    "access": "publish",
    "communities": "exactly_one",
    "new_community": True,
    "goals_per_community": "none",
}
RESPONSE = {
    "call_site": "analyze.output",
    "status": "captured",
    "communities": [
        {
            "community": "ibd_library",
            "new": False,
            "user_context": "ibd_library/qa_member",
            "goals_scope": "none",
            "goals": [],
        }
    ],
}


def folder(tmp, files):
    d = pathlib.Path(tempfile.mkdtemp(dir=tmp))
    for name, data in files.items():
        (d / name).write_text(json.dumps(data))
    return d


def rows(rs):
    t = compare.Table()
    compare.run_state_rows(t, "analyze", rs)
    return {r[1]: r[3] for r in t.rows}


def case_a_complete_run_folder_passes(tmp):
    d = folder(tmp, {
        "run.json": RUN,
        "publishing.json": PUBLISHING,
        "goal_chooser.analyze.output.request.json": REQUEST,
        "goal_chooser.analyze.output.response.json": RESPONSE,
    })
    got = rows(run_state(d, CALL_SITES["analyze"]))
    return all(got.values()) and len(got) == 3, got  # no events read: capture not checked


def case_each_fault_fails_its_row(tmp):
    d = folder(tmp, {
        "run.json": {**{k: v for k, v in RUN.items() if k != "created"}, "retain_finished_days": 7},
        "publishing.json": {**PUBLISHING, "active_step": "ready", "extra": "x"},
        "goal_chooser.analyze.output.request.json": {**REQUEST, "access": "admin"},
    })
    rs = run_state(d, CALL_SITES["analyze"])
    got = rows(rs)
    ok = (not any(got.values())
          and rs["missing_base_fields"] == ["created"]
          and rs["goal_chooser"]["analyze.output"]["response_faults"] == ["missing"]
          and any("extra" in f for f in rs["publishing_faults"])
          and any("finished" in f for f in rs["publishing_faults"])
          and rs["goal_chooser"]["analyze.output"]["request_faults"])
    return ok, rs


def case_no_run_folder_gives_no_run_state(tmp):
    return run_state(None, CALL_SITES["analyze"]) is None, "run_state(None)"


def events(tmp, commands):
    """A turn's event stream holding one Bash tool call per command."""
    d = pathlib.Path(tempfile.mkdtemp(dir=tmp)) / "turn01.jsonl"
    d.write_text("\n".join(json.dumps({"type": "assistant", "message": {"content": [
        {"type": "tool_use", "name": "Bash", "input": {"command": c}}]}}) for c in commands))
    return d


def case_capture_run_passes_and_capture_skipped_fails(tmp):
    d = folder(tmp, {
        "run.json": RUN,
        "publishing.json": PUBLISHING,
        "goal_chooser.analyze.output.request.json": REQUEST,
        "goal_chooser.analyze.output.response.json": RESPONSE,
    })
    ran = events(tmp, ["/symposium goal-chooser capture --skill symposium-metabolomics --call-site analyze.output"])
    skipped = events(tmp, ["/symposium goal-chooser response --skill symposium-metabolomics --call-site analyze.output"])
    row = "Goal chooser: each call site has a valid request and a valid, captured response, and the session ran `goal-chooser capture` for it"
    with_capture = rows(run_state(d, CALL_SITES["analyze"], chooser_captures([ran])))[row]
    without = rows(run_state(d, CALL_SITES["analyze"], chooser_captures([skipped])))[row]
    return with_capture and not without, {"with capture": with_capture, "without": without}


REPORT_TEXT = "# Technical report\n\n## At a glance\n\n## 1. Summary\n\n## 2. Data\n\n## 3. Results\n"


def closing_case(tmp, body):
    d = pathlib.Path(tempfile.mkdtemp(dir=tmp))
    pdf = d / "r.pdf"
    pdf.write_bytes(b"%PDF")
    (d / "run.json").write_text(json.dumps({**RUN, "report_pdf": str(pdf)}))
    closing = d / "closing.md"
    closing.write_text(body.replace("<pdf>", str(pdf)))
    report = {"artifact": {"name": "qa_member_scout_x_technical_report_v1", "created": "2026-11-23T13:00:00Z",
                           "text": REPORT_TEXT}}
    c, _ = conclusion([report], d / "run.json", closing)
    return c


def case_closing_must_be_the_report(tmp):
    full = closing_case(tmp, "Freed 1.2 GB.\n\n" + REPORT_TEXT + "\nInterpretation is available.\n\nReport file: <pdf>\n")
    summary = closing_case(tmp, "Publishing is finished. The gate accepted every artifact.\n\nReport file: <pdf>\n")
    ok = full["closing_missing_sections"] == [] and full["closing_last_line_ok"] and summary["closing_missing_sections"]
    return bool(ok), {"full": full["closing_missing_sections"], "summary": summary["closing_missing_sections"]}


def case_report_order_closes_publishing_before_the_closing_message(tmp):
    text = (HERE.parent / "reference" / "REPORT.md").read_text(encoding="utf-8")
    order = text.split("## 2.2 The order", 1)[1].split("## 2.3", 1)[0]
    closing = text.split("## 2.4 The closing message", 1)[1].split("\n# ", 1)[0]
    steps = re.findall(r"^(\d+)\. (.*)$", order, re.M)
    finish = next((int(n) for n, t in steps if "publishing finish" in t), None)
    send = next((int(n) for n, t in steps if "closing message" in t.lower()), None)
    ok = finish is not None and send is not None and finish < send and "is not part of the closing message" in closing
    return ok, {"publishing finish": finish, "closing message": send}


CASES = [
    ("a complete run folder passes every run-state row", case_a_complete_run_folder_passes),
    ("each fault fails its row", case_each_fault_fails_its_row),
    ("no run folder gives no run state", case_no_run_folder_gives_no_run_state),
    ("the goal-chooser row needs `goal-chooser capture` in the events", case_capture_run_passes_and_capture_skipped_fails),
    ("the conclusion row fails a closing message that is not the report", case_closing_must_be_the_report),
    ("REPORT.md closes publishing before the closing message, and keeps it out of it",
     case_report_order_closes_publishing_before_the_closing_message),
]


def main():
    bad = 0
    with tempfile.TemporaryDirectory() as tmp:
        for label, case in CASES:
            ok, detail = case(tmp)
            bad += not ok
            print(f"  [{'ok ' if ok else 'FAIL'}] {label}")
            if not ok:
                print(f"         {detail}")
    print(f"\n  rehearsal: {len(CASES) - bad}/{len(CASES)}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
