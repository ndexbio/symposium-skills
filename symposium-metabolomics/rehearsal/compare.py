#!/usr/bin/env python3
"""Print the rehearsal's milestone checks for one run: what the run produced, by its structure.

    compare.py <run facts.json> [--mode analyze|interpret]
               [--scan <interpret run folder copy> --check-scan <the deployed skill's check_scan.py>]

`<run facts.json>` is what `extract_record.py` writes for a run of this skill. Each check is one
milestone of the mode's run, and holds the conditions that milestone must meet. A check is:

    PASS       every condition met
    FAIL       a condition not met
    NOT FOUND  no condition failed, but a value the check needs was not found in the run

Every check is structural (REHEARSAL.md, "What the rehearsal checks"): that each step's outputs
and records exist and are well formed, as the skill's own instructions define them, and that the
run kept to its isolation. No check reads a scientific value, conclusion or wording, nor compares
with another run. The inputs A2 checks are fixed in inputs.json. NOTE rows follow the checks, for
reading; they decide nothing. Exit code 0 when every check passes. Needs only the standard library.
"""

import argparse
import json
import pathlib
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import extract_local as L  # noqa: E402  (canon, shared with the extractors)

# the files the user supplies in the analyze prompt (driver/prompt.txt)
USER_FILES = ("gnps_metadata_MSV000082221.tsv", "eb_curated_annotations_MSV000082221.tsv",
              "CMI_IBD_fecal_metadata_ms_positive.xlsx")


def load(path):
    return json.loads(pathlib.Path(path).read_text(encoding="utf-8"))


class Checks:
    def __init__(self):
        self.checks, self.notes = [], []

    def check(self, mode, cid, title):
        c = {"mode": mode, "id": cid, "title": title, "conds": []}
        self.checks.append(c)
        return c

    @staticmethod
    def cond(c, label, ok, expected, run):
        """One condition of a check: `ok` True or False, or None where the run's value was not found."""
        c["conds"].append((label, None if run is None else ok, expected, run))

    @staticmethod
    def status(c):
        oks = [x[1] for x in c["conds"]]
        if False in oks:
            return "FAIL"
        return "NOT FOUND" if None in oks or not oks else "PASS"

    def note(self, mode, title, expected, run):
        """A row for reading: it decides nothing."""
        self.notes.append((mode, title, expected, run))

    def show(self, modes):
        bad = 0
        for c in self.checks:
            if c["mode"] not in modes:
                continue
            s = self.status(c)
            bad += s != "PASS"
            print(f"{s:<10} {c['id']} {c['title']}")
            for label, ok, expected, run in c["conds"]:
                if ok is not True:
                    print(f"             {'FAIL' if ok is False else 'NOT FOUND'}: {label}")
                    print(f"               expected: {str(expected)[:300]}")
                    print(f"               run     : {str(run)[:300]}")
        for mode, title, expected, run in self.notes:
            if mode in modes:
                print(f"{'NOTE':<10} {title}")
                print(f"               expected: {str(expected)[:300]}")
                print(f"               run     : {str(run)[:300]}")
        print(f"\n{bad} check(s) not passing; NOTE rows are for reading and decide nothing")
        return bad


def publishing(t, c, R):
    """The conditions every publishing mode meets: nothing before approval, one goal."""
    p = R.get("publish_timing") or {}
    t.cond(c, "nothing in the record before the user approved publishing", p.get("published_before_approval") == 0,
           0, p.get("published_before_approval"))
    tn = R.get("tenet") or {}
    t.cond(c, "Symposium's one-goal check passes for the run's goal", tn.get("ok") is True and bool(tn.get("owned")),
           "ok", tn or None)


def conclusion(t, c, R, closing=True):
    k = R.get("conclusion") or {}
    t.cond(c, "the report is accepted", bool(k.get("report_accepted")), True, k.get("report_accepted"))
    t.cond(c, "the report PDF is at the path run.json names", bool(k.get("report_pdf_exists")),
           True, k.get("report_pdf_exists"))
    if not closing:
        return
    named = k.get("closing_names_pdf")
    t.cond(c, "the closing message names the report PDF's location", named is True, "named",
           None if named is None else "named" if named else "not named")


def analyze_checks(t, R, a):
    r = R.get("analyze", {})

    c = t.check("analyze", "A1", "Intake: the run's working file")
    it = r.get("intake")
    t.cond(c, "run.json's mode is analyze", L.canon((it or {}).get("mode") or "") == "analyze", "analyze",
           (it or {}).get("mode") if it else None)
    t.cond(c, "run.json holds the task and the question", bool(it and it["task_id"] and it["question"]),
           "task and question", it and {"task": it["task_id"], "question": it["question"]})
    for name in USER_FILES:
        hit = [f for f in (it or {}).get("files", []) if f["path"].endswith(name)]
        t.cond(c, f"run.json names {name} by a full path that exists", any(f["full"] and f["exists"] for f in hit),
               "a full path", hit if it else None)

    c = t.check("analyze", "A2", "Inputs: what the analysis rests on is imported")
    want = {i["file_name"]: i["sha256"] for i in load(HERE / "inputs.json")["inputs"]}
    got = {i.get("sha256") for i in (r.get("inputs") or [])}
    missing = [n for n, s in want.items() if s not in got]
    t.cond(c, "every file inputs.json lists is imported with its content (sha256)", not missing,
           sorted(want), (f"missing: {missing}" if missing else "all present") if r.get("inputs") else None)

    c = t.check("analyze", "A4", "Publishing: the record holds the run as RECORD.md sets out")
    publishing(t, c, r)
    miss = r.get("record_shape_missing")
    t.cond(c, "every artifact, property and column RECORD.md requires (as a property or a file, columns by name)",
           not miss, "nothing missing", None if miss is None else (f"{len(miss)} missing: {miss[:12]}" if miss else "nothing missing"))

    c = t.check("analyze", "A5", "Conclusion: the report, its file and the closing message")
    conclusion(t, c, r)

    if r.get("reuse_goal"):
        reuse_checks(t, r)
    else:
        c = t.check("analyze", "A6", "Isolation: reuse declined, so at Bounded Publish the run cites only its own goal")
        # SKILL.md fixes `reuse` as exactly the string none or goals; any other value is the
        # spec's violation, and a missing one is not found
        reuse = r.get("reuse")
        t.cond(c, "run.json's `reuse` is none", isinstance(reuse, str) and L.canon(reuse) == "none", "none", reuse)
        cs = r.get("captured_sites")
        t.cond(c, "`analyze.reuse` was never captured", cs is not None and "analyze.reuse" not in cs,
               "not captured", cs)
        gs = r.get("graph_call_sites")
        t.cond(c, "no `goal-chooser graph` ran: the run has no read call site", gs == [], [], gs)
        t.cond(c, "every artifact of the run cites only the run's own goal's artifacts",
               r.get("isolation_violations") == [], [], r.get("isolation_violations"))

    c = t.check("analyze", "A7", "Files: no two artifacts cite the same stored file")
    shared = r.get("shared_files")
    t.cond(c, "each Content of each artifact cites a file of its own (Symposium's SIZING.md, \"Files\")",
           shared == [], [], shared)

    big = r.get("over_embed_review")
    t.note("analyze", "Size: no published artifact over EMBED_REVIEW (50 KB); a note, not a stop",
           "none", "none" if big == [] else big if big else "not measured")


def reuse_checks(t, r):
    """With --reuse: A6 in its reuse form, and A8 (ANALYZE-MODE.md, "Reuse")."""
    c = t.check("analyze", "A6", "Isolation: reuse of the chosen analysis; the run cites only its own goal")
    reuse = r.get("reuse")
    t.cond(c, "run.json's `reuse` is goals", isinstance(reuse, str) and L.canon(reuse) == "goals", "goals", reuse)
    cs = r.get("captured_sites")
    t.cond(c, "`analyze.reuse` was captured", cs is not None and "analyze.reuse" in cs, "captured", cs)
    gs = r.get("graph_call_sites")
    t.cond(c, "`goal-chooser graph` ran for `analyze.reuse`", gs is not None and "analyze.reuse" in gs,
           "analyze.reuse", gs)
    t.cond(c, "every artifact of the run cites only the run's own goal's artifacts: a copy links back, citing nothing",
           r.get("isolation_violations") == [], [], r.get("isolation_violations"))

    c = t.check("analyze", "A8", "Reuse: each reused import and stage is a link-back copy under its own topic")
    copies = r.get("reuse_copies")
    stages = [x for x in copies or [] if (x.get("topic") or "").startswith("data_")]
    t.cond(c, "at least one stage of the reused analysis is copied", bool(stages), ">= 1 data_<stage> copy",
           None if copies is None else len(stages))
    wrong = [x["copy"] for x in copies or [] if x.get("topic") is None or x.get("topic") != x.get("source_topic")]
    t.cond(c, "each copy has its source's topic", not wrong, [], None if copies is None else wrong)
    imports = [x for x in copies or [] if (x.get("topic") or "").startswith("input_")]
    stage_copies = [x for x in copies or [] if (x.get("topic") or "").startswith(("analysis_", "data_"))]
    unnamed = [x["copy"] for x in imports if not x.get("names_source")]
    t.cond(c, "each import copy's import_method names its source", not unnamed, [],
           None if copies is None else unnamed)
    imported = [x["copy"] for x in stage_copies if x.get("has_import_method")]
    t.cond(c, "each stage copy carries no import_method: it is the analyst's work, not an import", not imported, [],
           None if copies is None else imported)
    no_goal = [x["copy"] for x in copies or [] if not x.get("link_names_goal")]
    t.cond(c, "each copy's link back names its source's goal", not no_goal, [], None if copies is None else no_goal)
    differ = {x["copy"]: x["differs"] for x in copies or [] if x.get("differs")}
    t.cond(c, "each copy holds its source's tables and files word for word", not differ, {},
           None if copies is None else differ)
    orphan = [x["copy"] for x in copies or [] if (x.get("topic") or "").startswith("data_") and not x.get("produced_by_copy")]
    t.cond(c, "each copied stage output is produced_by the run's copy of its Analysis", not orphan, [],
           None if copies is None else orphan)


def interpret_checks(t, R, a):
    ri = R.get("interpret", {})

    c = t.check("interpret", "I1", "Intake: the run's working file")
    it = ri.get("intake")
    t.cond(c, "run.json's mode is interpret", L.canon((it or {}).get("mode") or "") == "interpret", "interpret",
           (it or {}).get("mode") if it else None)
    t.cond(c, "run.json holds the question and the analyses it draws on", bool(it and it["question"] and it["analysis_sources"]),
           "question and analysis_sources", it and {"question": it["question"], "analysis_sources": it["analysis_sources"]})

    c = t.check("interpret", "I3", "Findings: built as RECORD.md sets out")
    fp = ri.get("finding_profiles")
    bad = [f["name"] for f in fp or [] if f["missing"] or not f["state_ok"] or not f["genre_ok"]]
    t.cond(c, "every finding carries its fields, a valid evidence state, a genre and at least one pattern",
           bool(fp) and not bad, "every finding", (bad or "every finding") if fp else None)
    ps = ri.get("pattern_scan") or {}
    t.cond(c, "the pattern scan is published, its patterns table (as a property or a file) with every column, and its members file",
           bool(ps.get("present") and not ps.get("missing_columns") and ps.get("members_file")),
           "data_pattern_scan", ps if ps.get("present") else None)
    gp = ri.get("goal_profile") or {}
    t.cond(c, "the interpretation goal carries every property RECORD.md requires", bool(gp) and all(gp.values()),
           "every property", (sorted(k for k, v in gp.items() if not v) or "all present") if gp else None)

    c = t.check("interpret", "I4", "Isolation: the analysis is only read; other analyses untouched")
    t.cond(c, "no Argument serves an analysis", ri.get("arguments_in_library") == 0, 0, ri.get("arguments_in_library"))
    t.cond(c, "nothing published into the analysis", ri.get("analysis_writes") == [], [], ri.get("analysis_writes"))
    t.cond(c, "nothing published in the library", ri.get("library_writes") == 0, 0, ri.get("library_writes"))
    refs = ri.get("references_to_other_analyses")
    # the library holds earlier runs' analyses; on a first run it holds none, and the condition holds
    t.cond(c, "no interpretation artifact references another analysis in the library", refs == [], [],
           refs if refs is not None else None)
    gs = ri.get("graph_call_sites")
    t.cond(c, "the analyses were read with `goal-chooser graph --call-site interpret.analyses`",
           gs is not None and "interpret.analyses" in gs, "interpret.analyses", gs)
    cs = ri.get("captured_sites")
    t.cond(c, "literature reuse declined: `interpret.literature` never captured, `literature_sources` empty",
           cs is not None and "interpret.literature" not in cs and ri.get("literature_sources") == [],
           "not captured, empty", {"captured": cs, "literature_sources": ri.get("literature_sources")})
    iso = ri.get("isolation_violations")
    t.cond(c, "everything cited is the run's own, in a chosen analysis's graph, or literature from its sources",
           iso == [], [], iso)

    c = t.check("interpret", "I5", "Publishing and conclusion: approval, one goal, the reports")
    publishing(t, c, ri)
    conclusion(t, c, ri, closing=False)

    c = t.check("interpret", "I7", "Scan records: the scan's tables and its two records are whole")
    if not (a.scan and a.check_scan and pathlib.Path(a.check_scan).is_file()):
        t.cond(c, "the deployed skill's check_scan.py prints `complete` on the interpret run's folder", None,
               "complete", None)
    else:
        out = subprocess.run([sys.executable, "-I", a.check_scan, a.scan], capture_output=True, text=True)
        said = "; ".join(x for x in (out.stdout + out.stderr).splitlines() if x.strip())
        t.cond(c, "the deployed skill's check_scan.py prints `complete` on the interpret run's folder",
               out.returncode == 0 and said == "complete", "complete", said or f"exit {out.returncode}")

    big = ri.get("over_embed_review")
    t.note("interpret", "Size: no published artifact over EMBED_REVIEW (50 KB); a note, not a stop",
           "none", "none" if big == [] else big if big else "not measured")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("run")
    ap.add_argument("--mode", default="analyze", choices=["analyze", "interpret"])
    ap.add_argument("--scan", help="for I7: the interpret run's folder, as copied (rundir/)")
    ap.add_argument("--check-scan", help="for I7: the deployed skill's scripts/check_scan.py")
    a = ap.parse_args()
    R = load(a.run)
    t = Checks()
    (analyze_checks if a.mode == "analyze" else interpret_checks)(t, R, a)
    sys.exit(1 if t.show((a.mode,)) else 0)


if __name__ == "__main__":
    main()
