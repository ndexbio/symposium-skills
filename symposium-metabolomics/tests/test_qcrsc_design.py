#!/usr/bin/env python3
"""Tests of `qcrsc.py design`: the design against batch, from the injection table alone, with no
pooled QCs. Run with the skill's own Python environment (numpy, pandas, scipy)."""

import json
import pathlib
import subprocess
import sys
import tempfile

SKILL = pathlib.Path(__file__).resolve().parent.parent
SCRIPT = SKILL / "scripts" / "qcrsc.py"


def run_design(rows, group="Group", time=None):
    """(exit code, summary, files) of `design` on an injection table of `rows`."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp = pathlib.Path(tmp)
        cols = list(rows[0].keys())
        (tmp / "inj.csv").write_text(",".join(cols) + "\n" + "\n".join(",".join(str(r[c]) for c in cols) for r in rows) + "\n")
        args = [sys.executable, str(SCRIPT), "design", "--injections", str(tmp / "inj.csv"),
                "--group-col", group, "--out", str(tmp / "out")]
        if time:
            args += ["--time-col", time]
        r = subprocess.run(args, capture_output=True, text=True)
        out = tmp / "out"
        summary = json.loads((out / "batch_correction_design_summary.json").read_text()) if r.returncode == 0 else None
        files = sorted(p.name for p in out.glob("*")) if out.is_dir() else []
        return r.returncode, summary, files, r.stdout + r.stderr


def table(plates, months, groups):
    """Study samples, one per (plate, month, group) triple, plus a blank per plate; no pooled QC."""
    rows, n = [], 0
    for p, m, g in zip(plates, months, groups):
        n += 1
        rows.append({"SampleID": f"s{n}", "SampleType": "Sample", "Order": n, "Batch": f"P{p}", "Group": g, "Month": m})
    for p in sorted(set(plates)):
        n += 1
        rows.append({"SampleID": f"b{n}", "SampleType": "Blank", "Order": n, "Batch": f"P{p}", "Group": "", "Month": ""})
    return rows


def case_time_run_with_plate_is_confounded():
    # each plate holds one stretch of time, as when later visits were run on later plates
    plates = [1] * 8 + [2] * 8 + [3] * 8 + [4] * 8
    months = [0] * 8 + [6] * 8 + [12] * 8 + [18] * 8
    groups = ["y", "n"] * 16
    code, s, files, out = run_design(table(plates, months, groups), time="Month")
    ok = (code == 0 and s["n_batches"] == 4 and s["time"]["verdict"] == "confounded" and s["time"]["r2"] > 0.99
          and s["group"]["verdict"] == "balanced" and "batch_correction_time_by_batch.csv" in files
          and "batch_correction_group_by_batch.csv" in files)
    return ok, (code, s, out)


def case_month_zero_is_kept():
    plates = [1] * 6 + [2] * 6
    months = [0, 0, 0, 6, 6, 6] * 2
    code, s, _, out = run_design(table(plates, months, ["y", "n"] * 6), time="Month")
    return code == 0 and s["time"]["n"] == 12 and s["time"]["verdict"] == "not confounded", (code, s, out)


def case_a_group_absent_from_a_plate_is_partly_confounded():
    plates = [1] * 6 + [2] * 6 + [3] * 6
    groups = ["y", "n"] * 3 + ["y", "n"] * 3 + ["n"] * 6
    code, s, _, out = run_design(table(plates, [0] * 18, groups))
    absent = {(x["group"], x["batch"]) for x in s["group"]["absent"]} if s else set()
    ok = code == 0 and ("y", "P3") in absent and s["group"]["verdict"] in ("partly confounded", "confounded")
    return ok and "time" not in s, (code, s, out)


def case_blanks_are_left_out():
    code, s, _, out = run_design(table([1, 1, 2, 2], [0, 6, 0, 6], ["y", "n", "y", "n"]), time="Month")
    return code == 0 and s["study_samples"] == 4, (code, s, out)


def case_a_missing_group_column_is_refused():
    code, s, _, out = run_design(table([1, 2], [0, 6], ["y", "n"]), group="Site")
    return code != 0 and "--group-col Site" in out, (code, out)


CASES = [
    ("time run with plate is confounded", case_time_run_with_plate_is_confounded),
    ("month 0 is kept in the time association", case_month_zero_is_kept),
    ("a group absent from a plate is at least partly confounded", case_a_group_absent_from_a_plate_is_partly_confounded),
    ("blanks are left out", case_blanks_are_left_out),
    ("a missing group column is refused", case_a_missing_group_column_is_refused),
]


def main():
    ok = 0
    for label, fn in CASES:
        good, detail = fn()
        ok += good
        print(f"  [{'ok ' if good else 'FAIL'}] {label}")
        if not good:
            print(f"         {detail}")
    print(f"\n  qcrsc.py design: {ok}/{len(CASES)}")
    return 0 if ok == len(CASES) else 1


if __name__ == "__main__":
    sys.exit(main())
