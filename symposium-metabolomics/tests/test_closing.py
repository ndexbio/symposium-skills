"""Tests of scripts/closing.py: it prints the closing message after its first line, from the
accepted report and the run's working file, and names what is missing.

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


def report(topic):
    return {"artifact": {"name": f"qa_member_scout_x_{topic}_v1", "type": "NonGroundable", "text": TEXT}}


def run(run_json, rep):
    with tempfile.TemporaryDirectory() as tmp:
        folder = pathlib.Path(tmp)
        (folder / "run.json").write_text(json.dumps(run_json))
        (folder / "report.json").write_text(json.dumps(rep))
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = closing.main([str(folder), "--report", str(folder / "report.json")])
        return code, out.getvalue(), err.getvalue()


def case_analyze_prints_the_report_the_interpretation_line_and_the_file():
    code, out, err = run(ANALYZE, report("technical_report"))
    want = TEXT.rstrip("\n") + "\n\n" + closing.INTERPRETATION_AVAILABLE + f"\n\nReport file: {ANALYZE['report_pdf']}\n"
    return code == 0 and out == want, out or err


def case_interpret_keeps_links_names_parked_items_and_both_files():
    code, out, err = run(dict(INTERPRET, parked=["DrugReadout and FoodReadout", "MASST", "MassQL"]), report("main_report"))
    lines = out.rstrip("\n").splitlines()
    ok = (code == 0 and out.startswith(TEXT.rstrip("\n"))
          and "(<@qa_member_scout_x_finding_v1>)" in out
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


CASES = [
    ("analyze: the report, the interpretation line, the report file", case_analyze_prints_the_report_the_interpretation_line_and_the_file),
    ("interpret: links as written, parked items, both report files", case_interpret_keeps_links_names_parked_items_and_both_files),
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
