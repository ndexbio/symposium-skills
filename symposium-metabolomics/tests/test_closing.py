"""Tests of scripts/closing.py: it prints the closing message after its first line, from the run's
working file, never the report's text; it checks the report is the mode's, and names what is
missing.

    python3 -I tests/test_closing.py

Standard library only; exits 0 when every case passes.
"""

import contextlib
import io
import json
import pathlib
import sys
import tempfile

SKILL = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SKILL / "scripts"))
import closing  # noqa: E402

TEXT = "# Report\n\nBile acids rise ([the finding](<@qa_member_scout_x_finding_v1>)).\n\n## 1. Results\n\nText.\n"
ANALYZE = {"mode": "analyze", "report_pdf": "/runs/x/x_analysis_20261204T203424Z_lib.pdf"}
INTERPRET = {"mode": "interpret", "report_pdf": "/runs/y/y_interpretation_20261204T211744Z_int.pdf",
             "full_report_pdf": "/runs/y/y_interpretation_full_20261204T211641Z_int.pdf"}


GOAL = "qa_member_principal_x_goal_v1"


def report(topic, goal=GOAL, short="x"):
    return {"artifact": {"name": f"qa_member_scout_{short}_{topic}_v1", "type": "NonGroundable", "text": TEXT,
                         "serves_goals": [f"@{goal}"]}}


def run(run_json, rep):
    with tempfile.TemporaryDirectory() as tmp:
        folder = pathlib.Path(tmp)
        (folder / "run.json").write_text(json.dumps(run_json))
        (folder / "publishing.json").write_text(json.dumps({"goal_short_name_default": "x", "published_goal_name": GOAL}))
        (folder / "report.json").write_text(json.dumps(rep))
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = closing.main([str(folder), "--report", str(folder / "report.json")])
        return code, out.getvalue(), err.getvalue()


def case_analyze_prints_the_interpretation_line_and_the_file():
    code, out, err = run(ANALYZE, report("technical_report"))
    want = closing.INTERPRETATION_AVAILABLE + f"\n\nReport file: {ANALYZE['report_pdf']}\n"
    return code == 0 and out == want, out or err


def case_interpret_names_parked_items_and_both_files():
    code, out, err = run(dict(INTERPRET, parked=["DrugReadout and FoodReadout", "MASST", "MassQL"]), report("main_report"))
    lines = out.rstrip("\n").splitlines()
    ok = (code == 0 and "Bile acids" not in out
          and "Parked, as you asked me to remind you: DrugReadout and FoodReadout, MASST and MassQL." in out
          and lines[-2] == f"Full report file: {INTERPRET['full_report_pdf']}"
          and lines[-1] == f"Report file: {INTERPRET['report_pdf']}")
    return ok, out or err


def case_interpret_without_parked_items_has_no_parked_line():
    code, out, err = run(INTERPRET, report("main_report"))
    return code == 0 and "Parked" not in out and "available on request" not in out, out or err


def case_the_report_must_be_the_modes():
    code, out, err = run(INTERPRET, report("report"))
    return code == 1 and not out and "is not a main_report artifact" in err, err


def case_parked_must_be_item_names():
    code, out, err = run(dict(INTERPRET, parked=[{"item": "MASST", "remind": "later"}]), report("main_report"))
    return code == 1 and not out and "parked is not a list of item names" in err, err


def case_a_missing_file_path_is_named():
    code, out, err = run({"mode": "interpret", "report_pdf": INTERPRET["report_pdf"]}, report("main_report"))
    return code == 1 and not out and "run.json has no full_report_pdf" in err, err


def case_a_topic_that_ends_in_the_reports_is_not_the_report():
    code, out, err = run(INTERPRET, report("source_smith_case_main_report"))
    return code == 1 and not out and "is not a main_report artifact" in err, err


def case_another_goals_report_is_not_the_runs():
    """Another goal's main report is refused: one of goal `y`, and one of goal `other_x`, whose
    name carries `_x_` too."""
    errs = [run(INTERPRET, report("main_report", goal="qa_member_principal_y_goal_v1", short="y")),
            run(INTERPRET, report("main_report", goal="qa_member_principal_other_x_goal_v1", short="other_x"))]
    return all(c == 1 and not o and "is not a main_report artifact" in e for c, o, e in errs), errs


CASES = [
    ("a topic ending in the report's is not the report", case_a_topic_that_ends_in_the_reports_is_not_the_report),
    ("another goal's report is not the run's", case_another_goals_report_is_not_the_runs),
    ("analyze: the interpretation line and the report file", case_analyze_prints_the_interpretation_line_and_the_file),
    ("interpret: parked items and both report files", case_interpret_names_parked_items_and_both_files),
    ("interpret: no parked line without parked items", case_interpret_without_parked_items_has_no_parked_line),
    ("the report must be the mode's", case_the_report_must_be_the_modes),
    ("parked holds item names only", case_parked_must_be_item_names),
    ("a missing file path is named", case_a_missing_file_path_is_named),
]


def main():
    ok = 0
    for label, fn in CASES:
        good, detail = fn()
        ok += good
        print(f"  [{'ok ' if good else 'FAIL'}] {label}")
        if not good:
            print(f"         {detail}")
    print(f"\n  closing.py: {ok}/{len(CASES)}")
    return 0 if ok == len(CASES) else 1


if __name__ == "__main__":
    sys.exit(main())
