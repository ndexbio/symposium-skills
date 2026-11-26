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

from extract_record import (CALL_SITES, added_back_count, chooser_captures, conclusion,  # noqa: E402
                            normalization_statement, per_feature, run_state)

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


def case_primary_family_is_retained_and_added_back(tmp):
    """RECORD.md, `results`: the primary family is the features retained by the filters and those
    the review added back; a removed feature not added back is outside it."""
    def row(i, retained, added, q):
        return {"row_id": str(i), "retained": retained, "added_back": added, "removed_by": "",
                "primary_log2fc": "-1.0", "primary_p": "0.001", "primary_q": q}
    table = ([row(i, "yes", "no", "0.01") for i in range(3)]
             + [row(10, "no", "yes", "0.02"), row(20, "no", "no", "")])
    got = per_feature(table, None)
    return (got["features"], got["q_lt_0.05"]) == (4, 4), {k: got[k] for k in ("features", "q_lt_0.05")}


REF = HERE.parent / "reference"


def case_review_stop_reads_the_review_section_first(tmp):
    """ANALYZE-MODE.md, the review stop: the review section is read in full before the review is
    computed, and the procedure states the flag rules; the section it names exists in ANALYZE.md."""
    mode = (REF / "ANALYZE-MODE.md").read_text(encoding="utf-8")
    stop = mode.split("3. **The removed-feature review", 1)[1].split("\n4. ", 1)[0]
    stop = " ".join(stop.split())
    ok = ('Read "Post-Analysis Review of Filtered-Out Features" in full before the review is computed' in stop
          and "states those rules with their cut-offs" in stop
          and "# 15\\. Post-Analysis Review of Filtered-Out Features" in (REF / "ANALYZE.md").read_text(encoding="utf-8"))
    return ok, stop[:300]


def case_similar_run_names_its_report_by_graph_and_topic(tmp):
    """SKILL.md, a similar run: its report is found in the goal's graph by the name RECORD.md
    gives it; RECORD.md names the analyze report's topic."""
    skill = " ".join((HERE.parent / "SKILL.md").read_text(encoding="utf-8")
                     .split("## A run is new, or it is said to exist already", 1)[1].split("\n## ", 1)[0].split())
    record = (REF / "RECORD.md").read_text(encoding="utf-8")
    ok = ("`graph --goal`" in skill and "reference/RECORD.md" in skill and '"no report yet"' in skill
          and "topic `technical_report`" in record)
    return ok, skill[:300]


def case_normalization_is_read_from_its_own_paragraph(tmp):
    """The normalization row reads the NORMALIZATION paragraph, not a sensitivity analysis that
    names another normalization."""
    sens = "SENSITIVITY. The primary models were repeated with rCLR normalization instead of TIC."
    proc = "BLANK_FILTER. Ratio 5.\nNORMALIZATION. Input state: raw. Method applied: sum (TIC), scaled to the median.\nTRANSFORMATION. log2."
    got = normalization_statement([sens, proc])
    return got.startswith("NORMALIZATION. Input state: raw. Method applied: sum (TIC)"), got


def case_normalization_heading_on_its_own_line(tmp):
    """A procedure written as `normalization:` with its text on the lines under it."""
    proc = "zeros: half minimum.\nnormalization:\n  input_state: raw. method: sum (TIC) over the retained features.\nnormalization_comparison:\n  status: run."
    got = normalization_statement([proc])
    return "method: sum (TIC)" in got and "status: run" not in got, got


def case_added_back_read_before_rescue(tmp):
    """The filter table's `added_back` column is the add-back, even where a `rescued` column
    (rescue off) sits beside it."""
    rows_ = [{"row_id": str(i), "rescued": "no", "added_back": "yes" if i < 2 else "no"} for i in range(5)]
    return added_back_count(rows_) == 2, added_back_count(rows_)


def case_closing_copies_the_artifact_and_publishes_what_was_approved(tmp):
    """REPORT.md: the closing message's report is copied from the accepted artifact; SKILL.md: a
    correction after approval is approved before it is published."""
    report = " ".join((REF / "REPORT.md").read_text(encoding="utf-8").split())
    skill = " ".join((HERE.parent / "SKILL.md").read_text(encoding="utf-8").split())
    ok = ("Copy it from the accepted artifact's text in the record, character for character." in report
          and "A correction found after approval is shown to the user and approved before it is published." in skill)
    return ok, "phrases present" if ok else "missing"


def case_symposium_is_found_by_invoking_it(tmp):
    """SKILL.md, "Before you start": `/symposium --help` comes first, and a search of the path or
    of the project's skills folder is said not to find Symposium."""
    text = (HERE.parent / "SKILL.md").read_text(encoding="utf-8")
    section = " ".join(text.split("## Before you start", 1)[1].split("\n## ", 1)[0].split())
    first = section.split(". ", 1)[0]
    ok = ("Symposium is a skill, found by invoking it" in first
          and section.find("/symposium --help") < section.find("missing")
          and "a search of the path or of this project's skills folder does not find it" in section)
    return ok, "phrases present" if ok else section[:300]


def case_goal_chooser_is_the_only_way_to_find_communities(tmp):
    """SKILL.md, "Choosing communities and goals": the goal chooser alone finds a community or
    goal, and its call site follows a successful `run start`."""
    skill = " ".join((HERE.parent / "SKILL.md").read_text(encoding="utf-8").split())
    ok = ("The goal chooser is the only way a mode finds a community or goal: before a community is "
          "captured, read nothing in it, and list no community's goals yourself." in skill
          and "so `run start` has succeeded first." in skill)
    return ok, "phrases present" if ok else "missing"


def case_short_name_refused_is_corrected_and_run_again(tmp):
    """SKILL.md, "Starting a run": the short name's form, and a refused one corrected and re-run."""
    skill = " ".join((HERE.parent / "SKILL.md").read_text(encoding="utf-8").split())
    ok = ("The short name is lowercase letters and digits joined by underscores; where `run start` "
          "refuses one, correct it and run it again." in skill)
    return ok, "phrase present" if ok else "missing"


def case_scripts_are_kept_in_the_run_code_folder(tmp):
    """SKILL.md, "On scripts": code is written in the run's `code/` folder, apart from `fetched/`,
    and run with `python3 -I`."""
    skill = " ".join((HERE.parent / "SKILL.md").read_text(encoding="utf-8").split())
    ok = ("Write it in the run's `code/` folder, apart from the fetched copies in `fetched/`, run it "
          "with `python3 -I`, passing the data's paths as arguments" in skill)
    return ok, "phrase present" if ok else "missing"


CASES = [
    ("a complete run folder passes every run-state row", case_a_complete_run_folder_passes),
    ("scripts are kept in the run's `code/` folder and run with `python3 -I`",
     case_scripts_are_kept_in_the_run_code_folder),
    ("the goal chooser is the only way to find a community or goal, after `run start`",
     case_goal_chooser_is_the_only_way_to_find_communities),
    ("a refused short name is corrected and `run start` run again",
     case_short_name_refused_is_corrected_and_run_again),
    ("Symposium is found by invoking `/symposium --help`, not by a path search",
     case_symposium_is_found_by_invoking_it),
    ("a normalization heading on its own line is read with its text", case_normalization_heading_on_its_own_line),
    ("the add-back is read from `added_back`, not a rescue column", case_added_back_read_before_rescue),
    ("the closing copies the artifact; a correction after approval is approved first",
     case_closing_copies_the_artifact_and_publishes_what_was_approved),
    ("the review stop reads the review section in full first", case_review_stop_reads_the_review_section_first),
    ("a similar run's report is found in the goal's graph by its RECORD.md name",
     case_similar_run_names_its_report_by_graph_and_topic),
    ("the normalization is read from its own paragraph", case_normalization_is_read_from_its_own_paragraph),
    ("the primary family is the retained and the added-back features", case_primary_family_is_retained_and_added_back),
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
