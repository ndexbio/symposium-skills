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
                            finding_profile, normalization_statement, pattern_scan, per_feature, pointer_mismatch,
                            pointer_sources, run_state)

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
    ok = ("Copy it from the accepted artifact's text in the record, character for character:" in report
          and "A correction found after approval is shown to the user and approved before it is published." in skill)
    return ok, "phrases present" if ok else "missing"


def case_cohort_study_found_by_its_doi(tmp):
    """compare.py: the cohort's own study counts when cited by its DOI, not only by gold's location."""
    by_doi = compare.core_sources_missing(["https://doi.org/10.1093/ibd/izaa262", "10.1038/s41564-023-01549-x"])
    without = compare.core_sources_missing(["10.1038/s41564-023-01549-x"])
    ok = by_doi == [] and without == ["the published study of this cohort (UCSD surgery study)"]
    return ok, f"by DOI: {by_doi}; without: {without}"


def case_closing_names_parked_items_only_when_asked(tmp):
    """REPORT.md, "The closing message": parked items get one line only where the user asked to be
    reminded of them."""
    report = " ".join((REF / "REPORT.md").read_text(encoding="utf-8").split())
    ok = ("**for interpretation, where the user asked to be reminded of parked items, one line** naming them."
          in report)
    return ok, "phrase present" if ok else "missing"


def case_mode_line_is_the_first_text_even_after_a_tool_call(tmp):
    """SKILL.md and QUERY-MODE.md: the mode line is the first text; where a tool call came first,
    it is written before the next one."""
    skill = " ".join((HERE.parent / "SKILL.md").read_text(encoding="utf-8").split())
    query = " ".join((REF / "QUERY-MODE.md").read_text(encoding="utf-8").split())
    need = [(skill, "**Your first text is one line, written from the request alone:"),
            (skill, "Where a tool call has already come first, write it before the next one.**"),
            (query, "Your first text is one line, from the request alone: `Starting query:`"),
            (query, "Write it before any tool call; where one has already come first, write it before the next.")]
    missing = [p for t, p in need if p not in t]
    return not missing, missing or "phrases present"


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


MAIN_TEXT = ("# How surgery relates to the stool metabolome: main report\n\n"
             "> **SUMMARY IN PLAIN LANGUAGE**\n> Conjugated bile acids are higher after surgery.\n\n"
             "## 1. Finding 1: Conjugated bile acids rise\n\n**Observed.** +0.45 z (p = 0.007). "
             "Full report, [section 5](@x_report_v1).\n\n## Sources\n\n[1] Fang et al. 2021.\n")


def interpret_closing(tmp, body, with_main=True):
    d = pathlib.Path(tempfile.mkdtemp(dir=tmp))
    pdf = d / "r.pdf"
    pdf.write_bytes(b"%PDF")
    (d / "run.json").write_text(json.dumps({**RUN, "report_pdf": str(pdf)}))
    closing = d / "closing.md"
    closing.write_text(body.replace("<pdf>", str(pdf)))
    arts = [{"artifact": {"name": "qa_member_scout_x_report_v1", "created": "2026-11-23T13:00:00Z",
                          "text": "# Full report\n\n## 1. Analysis sources\n\n- lib\n"}}]
    if with_main:
        arts.append({"artifact": {"name": "qa_member_scout_x_main_report_v1", "created": "2026-11-23T13:01:00Z",
                                  "text": MAIN_TEXT}})
    c, _ = conclusion(arts, d / "run.json", closing, main_only=True)
    return c


def case_interpret_closing_copies_the_main_report_artifact(tmp):
    """extract_record.py: the interpret closing is checked paragraph by paragraph against the
    accepted `main_report`; without one the report is not accepted."""
    tail = "\nFull report file: /f.pdf\nReport file: <pdf>\n"
    good = interpret_closing(tmp, "Freed 49 MB.\n\n" + MAIN_TEXT + tail)
    rewritten = interpret_closing(tmp, "Freed 49 MB.\n\n" + MAIN_TEXT.replace("+0.45 z", "+0.5 z") + tail)
    no_main = interpret_closing(tmp, "Freed 49 MB.\n\n" + MAIN_TEXT + tail, with_main=False)
    ok = (good["report_accepted"] and good["closing_missing_sections"] == [] and good["closing_last_line_ok"]
          and rewritten["closing_missing_sections"] and not no_main["report_accepted"])
    return bool(ok), {"good": good["closing_missing_sections"], "rewritten": rewritten["closing_missing_sections"],
                      "no_main": no_main["report_accepted"]}


def case_finding_carries_its_hypothesis_fields(tmp):
    """extract_record.py: a finding carries evidence_state, evidence_tier, tag, genre and patterns,
    its verdict opening with the state (RECORD.md, "A finding")."""
    full = {"artifact": {"name": "f1", "evidence_state": "PROPOSED", "evidence_tier": "Established",
                         "tag": "Inferred", "genre": "finding", "patterns": ["P1"],
                         "verdict": "Conjugated bile acids are higher"}}
    thin = {"artifact": {"name": "f2", "genre": "assessment", "verdict": "Inconclusive"}}
    a, b = finding_profile(full), finding_profile(thin)
    ok = (not a["missing"] and a["state_ok"] and a["genre_ok"]
          and set(b["missing"]) == {"evidence_state", "evidence_tier", "tag", "patterns"} and not b["state_ok"])
    return ok, {"full": a, "thin": b}


def case_pattern_scan_holds_every_column_and_its_members(tmp):
    """extract_record.py: the pattern scan's Data holds `patterns` with every column and the
    `pattern_members` file."""
    cols = "pattern_id,theme,title,members,lower,higher,mean_log2fc,tier,tag,verdict,meaning"
    row = "P1,Bile acids,Conjugated bile acids higher,16,3,13,1.25,Established,Inferred,pursue,malabsorption"
    good = {"artifact": {"name": "qa_member_researcher_x_data_pattern_scan_v1", "created": "t",
                         "patterns": cols + "\n" + row + "\n"},
            "objects": [{"type": "Content", "name": "patterns_csv"}, {"type": "Content", "name": "pattern_members_download"}]}
    short = {"artifact": {"name": "qa_member_researcher_x_data_pattern_scan_v1", "created": "t",
                          "patterns": "pattern_id,theme,tier\nP1,Bile acids,Established\n"},
             "objects": [{"type": "Content", "name": "patterns_csv"}]}
    a, b, c = pattern_scan([good]), pattern_scan([short]), pattern_scan([])
    ok = (a["present"] and not a["missing_columns"] and a["members_file"] and a["patterns"] == 1
          and b["missing_columns"] and not b["members_file"] and not c["present"])
    return bool(ok), {"good": a, "short": b, "none": c}


def case_record_states_types_and_the_main_report(tmp):
    """RECORD.md and REPORT.md: the rule for types, the report and hand-off as NonGroundable, the
    main report as its own artifact copied by the closing, and genre for findings."""
    rec = " ".join((REF / "RECORD.md").read_text(encoding="utf-8").split())
    rep = " ".join((REF / "REPORT.md").read_text(encoding="utf-8").split())
    need = [
        (rec, "which type each metabolomics structure becomes, and how a composite structure is split across artifacts that cite one another, is this document's"),
        (rec, "each a NonGroundable: they orient a reader, and nothing is argued from them."),
        (rec, "| Main report | `main_report` | a NonGroundable, published once the full report is accepted"),
        (rec, "| Pattern scan | `analysis_pattern_scan`, output `data_pattern_scan` |"),
        (rec, "## A finding"),
        (rec, "`genre` is `finding` for a claim about the biology, and `assessment` for a claim about what the data can support"),
        (rep, "For interpretation, the main report: the accepted `main_report` artifact's text."),
        (rep, "published as its own artifact, topic `main_report`"),
    ]
    missing = [p for t, p in need if p not in t]
    return not missing, missing or "phrases present"


def case_same_community_pointer_is_found_and_compared(tmp):
    """extract_record.py: a pointer naming its source by an `@` link or in `inputs` is found, and
    its rows are compared cell by cell with the source's stored file."""
    d = pathlib.Path(tempfile.mkdtemp(dir=tmp))
    src_name = "qa_member_analyst_x_data_statistics_v1"
    (d / f"{src_name}.results_download").write_text("row_id\tprimary_q\tclass\n15\t0.007\tbile acid\n16\t0.2\tlipid\n")
    src = {"artifact": {"name": src_name}, "objects": [{"type": "Content", "name": "results_download"}]}
    names = {src_name: src}
    by_link = {"artifact": {"name": "p1", "import_method": f"Pointer to [the statistics](@{src_name})",
                            "rows": "row_id,primary_q\n15,0.007\n"}}
    by_inputs = {"artifact": {"name": "p2", "inputs": [f"@{src_name}"], "rows": "row_id,primary_q\n15,0.007\n"}}
    changed = {"artifact": {"name": "p3", "inputs": [f"@{src_name}"], "rows": "row_id,primary_q\n15,0.01\n"}}
    ok = (pointer_sources(by_link, names) == [src_name] and pointer_sources(by_inputs, names) == [src_name]
          and pointer_mismatch(by_link, src, d) == 0 and pointer_mismatch(changed, src, d) == 1)
    return ok, {"link": pointer_sources(by_link, names), "changed": pointer_mismatch(changed, src, d)}


def case_closing_is_pasted_and_corrections_approved(tmp):
    """REPORT.md: the freed line comes first, the report is pasted as read from the record, and a
    change found while replacing references is approved before the report is published;
    RECORD.md: the evidence state is a property of its own."""
    rep = " ".join((REF / "REPORT.md").read_text(encoding="utf-8").split())
    rec = " ".join((REF / "RECORD.md").read_text(encoding="utf-8").split())
    need = [(rep, "1. **The first line**: how much space the run's folder freed"),
            (rep, "read it from your copy of the record and paste it as read; do not write it again."),
            (rep, "A change to the approved text found while doing so is shown to the user, and approved, before the report is published."),
            (rec, "| the properties `evidence_state`, `evidence_tier` and `tag` |")]
    missing = [p for t, p in need if p not in t]
    return not missing, missing or "phrases present"


def case_pointer_tables_matched_to_their_own_files(tmp):
    """extract_record.py: a pointer copying two tables that share row_ids is compared with each
    table's own source file, and a changed cell is still caught."""
    d = pathlib.Path(tempfile.mkdtemp(dir=tmp))
    n = "qa_member_analyst_x_data_followup_surgery_type_v1"
    (d / f"{n}.colectomy_baseline_download").write_text("row_id\tlog2fc\n15\t2.3\n16\t-0.4\n")
    (d / f"{n}.ileocolonic_baseline_download").write_text("row_id\tlog2fc\n15\t1.3\n16\t0.1\n")
    src = {"artifact": {"name": n}, "objects": [{"type": "Content", "name": "colectomy_baseline_download"},
                                                 {"type": "Content", "name": "ileocolonic_baseline_download"}]}
    good = {"artifact": {"name": "p", "colectomy_baseline": "row_id,log2fc\n15,2.3\n16,-0.4\n",
                         "ileocolonic_baseline": "row_id,log2fc\n15,1.3\n16,0.1\n"}}
    bad = {"artifact": {"name": "p", "colectomy_baseline": "row_id,log2fc\n15,2.3\n16,-0.4\n",
                        "ileocolonic_baseline": "row_id,log2fc\n15,1.4\n16,0.1\n"}}
    a, b = pointer_mismatch(good, src, d), pointer_mismatch(bad, src, d)
    return a == 0 and b == 1, {"good": a, "bad": b}


def case_approval_time_capture_state_and_full_closing(tmp):
    """SKILL.md: the approval time is written first, and every call site runs capture; RECORD.md: a
    result the data cannot settle is UNTESTED; REPORT.md: the closing is never shortened and nothing
    comes between the freed line and the report."""
    skill = " ".join((HERE.parent / "SKILL.md").read_text(encoding="utf-8").split())
    rec = " ".join((REF / "RECORD.md").read_text(encoding="utf-8").split())
    rep = " ".join((REF / "REPORT.md").read_text(encoding="utf-8").split())
    need = [(skill, "the time the user's approval arrived, in UTC, as `draft_approved_at`, written before anything else is done on approval;"),
            (skill, "Every call site runs `goal-chooser capture`, also where the user's prompt already names all it asks; only the dialog that follows capture writes a response."),
            (rec, "`evidence_state` is exactly one of the four; a result the data cannot settle, such as a time effect confounded with plate, is UNTESTED."),
            (rep, "nothing comes between it and the report."),
            (rep, "Never shorten it, whatever its length;")]
    missing = [p for t, p in need if p not in t]
    return not missing, missing or "phrases present"



def case_the_minimum_symposium_version_and_its_check(tmp):
    """SKILL.md, "Before you start": the declared minimum Symposium skill version on one line, a
    plain MAJOR.MINOR.PATCH, immediately before the boilerplate, which is word for word the same in
    every skill built on Symposium."""
    s = " ".join((HERE.parent / "SKILL.md").read_text(encoding="utf-8").split())
    value = "**Minimum Symposium skill version (`min_symposium_skill_ver`):** `0.4.2`"
    p1 = "**Symposium is a skill, found by invoking it.** Run `/symposium --help --check-min-version <min_symposium_skill_ver>` first, with the value on the line above. Symposium is installed as a skill of the user's or the project's, not a command on the path, so a search of the path or of this project's skills folder does not find it. Only where `/symposium --help` cannot run is the **Symposium skill** missing; it is required. Say so, and point the user at **https://github.com/ndexbio/symposium/releases** to install it alongside this one."
    p2 = "**Symposium checks its own version, as a warning only.** Its output's `version_check.statement` begins `Version success` or `Version mismatch`, the two outcomes it gives. On `Version mismatch`, give the user the statement as a warning and go on. On `Version success`, or where the output carries neither statement, go on."
    import re as _re
    declared = _re.findall(r"\*\*Minimum Symposium skill version \(`min_symposium_skill_ver`\):\*\* `([^`]*)`", s)
    problems = []
    if len(declared) != 1 or not _re.fullmatch(r"\d+\.\d+\.\d+", declared[0]):
        problems.append(f"the value line: {declared}")
    if f"{value} {p1} {p2}" not in s:
        problems.append("the value line, then the boilerplate, word for word")
    return not problems, problems or "present"


CASES = [
    ("the minimum Symposium version, and the boilerplate that checks it", case_the_minimum_symposium_version_and_its_check),
    ("a complete run folder passes every run-state row", case_a_complete_run_folder_passes),
    ("a pointer's tables are matched to their own source files", case_pointer_tables_matched_to_their_own_files),
    ("approval time first, capture at every call site, UNTESTED, the closing never shortened",
     case_approval_time_capture_state_and_full_closing),
    ("a same-community pointer is found by its link and compared with its file",
     case_same_community_pointer_is_found_and_compared),
    ("the closing is pasted from the record, freed line first; changes after approval are approved",
     case_closing_is_pasted_and_corrections_approved),
    ("the interpret closing copies the accepted main report artifact", case_interpret_closing_copies_the_main_report_artifact),
    ("a finding carries its hypothesis's state, tier, tag, genre and patterns", case_finding_carries_its_hypothesis_fields),
    ("the pattern scan holds every column and its members file", case_pattern_scan_holds_every_column_and_its_members),
    ("RECORD.md and REPORT.md state the types, the main report and genre", case_record_states_types_and_the_main_report),
    ("the cohort's study is found by its DOI", case_cohort_study_found_by_its_doi),
    ("the closing names parked items only where the user asked to be reminded",
     case_closing_names_parked_items_only_when_asked),
    ("scripts are kept in the run's `code/` folder and run with `python3 -I`",
     case_scripts_are_kept_in_the_run_code_folder),
    ("the goal chooser is the only way to find a community or goal, after `run start`",
     case_goal_chooser_is_the_only_way_to_find_communities),
    ("a refused short name is corrected and `run start` run again",
     case_short_name_refused_is_corrected_and_run_again),
    ("the mode line is the first text, written before the next tool call where one came first",
     case_mode_line_is_the_first_text_even_after_a_tool_call),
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
