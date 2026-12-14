"""The skill's own tests: each case reads the skill's files (SKILL.md and reference/) and checks
that they state what the skill does, in the words it states it.

    python3 tests/test_skill.py

Standard library only; exits 0 when every case passes.
"""

import json
import re
import pathlib
import sys

SKILL = pathlib.Path(__file__).resolve().parent.parent
REF = SKILL / "reference"


def case_report_order_closes_publishing_before_the_closing_message():
    text = (SKILL / "reference" / "REPORT.md").read_text(encoding="utf-8")
    order = text.split("## 2.2 The order", 1)[1].split("## 2.3", 1)[0]
    closing = text.split("## 2.4 The closing message", 1)[1].split("\n# ", 1)[0]
    steps = re.findall(r"^(\d+)\. (.*)$", order, re.M)
    finish = next((int(n) for n, t in steps if "publishing finish" in t), None)
    send = next((int(n) for n, t in steps if "closing message" in t.lower()), None)
    ok = finish is not None and send is not None and finish < send and "is not part of the closing message" in closing
    return ok, {"publishing finish": finish, "closing message": send}


def case_publishing_waits_for_what_leaves_this_machine():
    """REPORT.md, "The order": the user's confirmation of what leaves this machine is a step of its
    own, after the draft is approved and before anything is published; both modes list it as a stop
    of its own, and SKILL.md says approving the draft is not approval to publish. The approval of
    the draft is recorded first, as `draft_approved_at`."""
    text = (REF / "REPORT.md").read_text(encoding="utf-8")
    order = text.split("## 2.2 The order", 1)[1].split("## 2.3", 1)[0]
    steps = re.findall(r"^(\d+)\. (.*)$", order, re.M)
    approve = next((int(n) for n, t in steps if t.startswith("The user approves the draft") and "draft_approved_at" in t), None)
    confirm = next((int(n) for n, t in steps if "Confirm what leaves this machine" in t), None)
    publish = next((int(n) for n, t in steps if t.startswith("Publish")), None)
    modes = [" ".join((REF / f).read_text(encoding="utf-8").split()) for f in ("ANALYZE-MODE.md", "INTERPRET-MODE.md")]
    skill = " ".join((SKILL / "SKILL.md").read_text(encoding="utf-8").split())
    ok = (None not in (approve, confirm, publish) and approve < confirm < publish
          and all("approving the draft is not approval to publish" in m for m in modes)
          and "approving the draft is not approval to publish" in skill)
    return ok, {"approve": approve, "confirm": confirm, "publish": publish}


def case_review_stop_reads_the_review_section_first():
    """ANALYZE-MODE.md, the review stop: the review section is read in full before the review is
    computed, and the procedure states the flag rules; the section it names exists in ANALYZE.md."""
    mode = (REF / "ANALYZE-MODE.md").read_text(encoding="utf-8")
    stop = mode.split("3. **The removed-feature review", 1)[1].split("\n4. ", 1)[0]
    stop = " ".join(stop.split())
    ok = ('Read "Post-Analysis Review of Filtered-Out Features" in full before the review is computed' in stop
          and "states those rules with their cut-offs" in stop
          and "# 15\\. Post-Analysis Review of Filtered-Out Features" in (REF / "ANALYZE.md").read_text(encoding="utf-8"))
    return ok, stop[:300]


def case_similar_run_is_found_by_its_properties_alone():
    """SKILL.md, a similar run: it is found and shown by its goal's name and properties, its work
    not opened; asking about it is a query, which captures it."""
    skill = " ".join((SKILL / "SKILL.md").read_text(encoding="utf-8")
                     .split("## A run is new, or it is said to exist already", 1)[1].split("\n## ", 1)[0].split())
    ok = ("their names and properties, and nothing of their work" in skill
          and "its work is not opened" in skill and "`graph --goal`" not in skill)
    return ok, skill[:300]


def case_closing_carries_no_report_text_and_publishes_what_was_approved():
    """REPORT.md: the closing message carries no report text, only what closing.py prints; SKILL.md:
    a correction after approval is approved before it is published."""
    report = " ".join((REF / "REPORT.md").read_text(encoding="utf-8").split())
    skill = " ".join((SKILL / "SKILL.md").read_text(encoding="utf-8").split())
    ok = ("The report's text is not part of the closing message: the user reads it in the report file." in report
          and "A correction found after approval is shown to the user and approved before it is published." in skill)
    return ok, "phrases present" if ok else "missing"


def case_closing_names_parked_items_only_when_asked():
    """REPORT.md, "The closing message": parked items get one line only where the working file
    lists them."""
    report = " ".join((REF / "REPORT.md").read_text(encoding="utf-8").split())
    ok = ("**for interpretation, one line** naming the working file's `parked` items, where it has any;"
          in report)
    return ok, "phrase present" if ok else "missing"


def case_mode_line_is_the_first_text_even_after_a_tool_call():
    """SKILL.md and QUERY-MODE.md: the mode line is the first text; where a tool call came first,
    it is written before the next one."""
    skill = " ".join((SKILL / "SKILL.md").read_text(encoding="utf-8").split())
    query = " ".join((REF / "QUERY-MODE.md").read_text(encoding="utf-8").split())
    need = [(skill, "**Your first text is one line, written from the request alone:"),
            (skill, "Where a tool call has already come first, write it before the next one.**"),
            (query, "Your first text is one line, from the request alone: `Starting query:`"),
            (query, "Write it before any tool call; where one has already come first, write it before the next.")]
    missing = [p for t, p in need if p not in t]
    return not missing, missing or "phrases present"


def case_symposium_is_found_by_invoking_it():
    """SKILL.md, "Before you start": `/symposium --help` comes first, and a search of the path or
    of the project's skills folder is said not to find Symposium."""
    text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
    section = " ".join(text.split("## Before you start", 1)[1].split("\n## ", 1)[0].split())
    first = section.split(". ", 1)[0]
    ok = ("Symposium is a skill, found by invoking it" in first
          and section.find("/symposium --help") < section.find("missing")
          and "a search of the path or of this project's skills folder does not find it" in section)
    return ok, "phrases present" if ok else section[:300]


def case_goal_chooser_is_the_only_way_to_find_communities():
    """SKILL.md, "Choosing communities and goals": the goal chooser alone finds a community or
    goal, and its call site follows a successful `run start`."""
    skill = " ".join((SKILL / "SKILL.md").read_text(encoding="utf-8").split())
    ok = ("The goal chooser is the only way a mode finds a community or goal: list no community's "
          "goals yourself." in skill
          and "so `run start` has succeeded first." in skill)
    return ok, "phrases present" if ok else "missing"


def case_short_name_refused_is_corrected_and_run_again():
    """SKILL.md, "Starting a run": the short name's form, and a refused one corrected and re-run."""
    skill = " ".join((SKILL / "SKILL.md").read_text(encoding="utf-8").split())
    ok = ("The short name is lowercase letters and digits joined by underscores; where `run start` "
          "refuses one, correct it and run it again." in skill)
    return ok, "phrase present" if ok else "missing"


def case_scripts_are_kept_in_the_run_code_folder():
    """SKILL.md, "On scripts": code is written in the run's `code/` folder, apart from `fetched/`,
    and run through the memory guard with `python3 -I`."""
    skill = " ".join((SKILL / "SKILL.md").read_text(encoding="utf-8").split())
    ok = ("Write it in the run's `code/` folder, apart from the fetched copies in `fetched/`, pass "
          "the data's paths as arguments" in skill
          and "`python3 -I <skill>/scripts/run_limited.py <script> <args…>`, never directly" in skill)
    return ok, "phrase present" if ok else "missing"


def case_record_states_types_and_the_main_report():
    """RECORD.md and REPORT.md: the rule for types, the technical report as a NonGroundable, the
    main report as its own artifact checked by the closing, and genre for findings."""
    rec = " ".join((REF / "RECORD.md").read_text(encoding="utf-8").split())
    rep = " ".join((REF / "REPORT.md").read_text(encoding="utf-8").split())
    need = [
        (rec, "which type each metabolomics structure becomes, and how a composite structure is split across artifacts that cite one another, is this document's"),
        (rec, "a NonGroundable: it orients a reader, and nothing is argued from it."),
        (rec, "| Main report | `main_report` | a NonGroundable, published once the full report is accepted"),
        (rec, "| Pattern scan | `analysis_pattern_scan`, output `data_pattern_scan` |"),
        (rec, "## A finding"),
        (rec, "`genre` is `finding` for a claim about the biology, and `assessment` for a claim about what the data can support"),
        (rep, "for interpretation, the accepted `main_report`."),
        (rep, "published as its own artifact, topic `main_report`"),
    ]
    missing = [p for t, p in need if p not in t]
    return not missing, missing or "phrases present"


def case_closing_is_pasted_and_corrections_approved():
    """REPORT.md: the freed line comes first, closing.py's output is pasted as it prints it, and a
    change found while replacing references is approved before the report is published;
    RECORD.md: the evidence state is a property of its own."""
    rep = " ".join((REF / "REPORT.md").read_text(encoding="utf-8").split())
    rec = " ".join((REF / "RECORD.md").read_text(encoding="utf-8").split())
    need = [(rep, "1. **The first line**: how much space the run's folder freed"),
            (rep, "--report <the accepted report's JSON in your copy of the record>`**, pasted as it prints it,"),
            (rep, "A change to the approved text found while doing so is shown to the user, and approved, before the report is published."),
            (rec, "| the properties `evidence_state`, `evidence_tier` and `tag` |")]
    missing = [p for t, p in need if p not in t]
    return not missing, missing or "phrases present"


def case_approval_time_capture_state_and_full_closing():
    """SKILL.md: the approval time is written first, and every call site runs capture; RECORD.md: a
    result the data cannot settle is UNTESTED; REPORT.md: the closing carries no report text, and
    the draft is offered by its file's path."""
    skill = " ".join((SKILL / "SKILL.md").read_text(encoding="utf-8").split())
    rec = " ".join((REF / "RECORD.md").read_text(encoding="utf-8").split())
    rep = " ".join((REF / "REPORT.md").read_text(encoding="utf-8").split())
    need = [(skill, "the time the user approved the draft, in UTC, as `draft_approved_at`, written before anything else is done on that approval;"),
            (skill, "Every call site runs `goal-chooser capture`, also where the user's prompt already names all it asks; only the dialog that follows capture writes a response."),
            (rec, "`evidence_state` is exactly one of the four; a result the data cannot settle, such as a time effect confounded with plate, is UNTESTED."),
            (rep, "The report's text is not part of the closing message: the user reads it in the report file."),
            (rep, "It never quotes, summarizes or excerpts the report;")]
    missing = [p for t, p in need if p not in t]
    return not missing, missing or "phrases present"


def case_the_minimum_symposium_version_and_its_check():
    """SKILL.md, "Before you start": the declared minimum Symposium skill version on one line, a
    plain MAJOR.MINOR.PATCH, immediately before the boilerplate, which is word for word the same in
    every skill built on Symposium."""
    s = " ".join((SKILL / "SKILL.md").read_text(encoding="utf-8").split())
    value = "**Minimum Symposium skill version (`min_symposium_skill_ver`):** `0.4.3`"
    p1 = "**Symposium is a skill, found by invoking it.** Run `/symposium --help --check-min-version <min_symposium_skill_ver>` first, with the value on the line above. Symposium is installed as a skill of the user's or the project's, not a command on the path, so a search of the path or of this project's skills folder does not find it. Only where `/symposium --help` cannot run is the **Symposium skill** missing; it is required. Say so, and point the user at **https://github.com/ndexbio/symposium/releases** to install it alongside this one."
    p2 = "**Symposium checks its own version, as a warning only.** Its output's `version_check.statement` begins `Version success` or `Version mismatch`, the two outcomes it gives. On `Version mismatch`, give the user the statement as a warning and go on. On `Version success`, or where the output carries neither statement, go on."
    declared = re.findall(r"\*\*Minimum Symposium skill version \(`min_symposium_skill_ver`\):\*\* `([^`]*)`", s)
    problems = []
    if len(declared) != 1 or not re.fullmatch(r"\d+\.\d+\.\d+", declared[0]):
        problems.append(f"the value line: {declared}")
    if f"{value} {p1} {p2}" not in s:
        problems.append("the value line, then the boilerplate, word for word")
    return not problems, problems or "present"


def case_python_runs_in_the_skills_own_environment():
    """SKILL.md, "Before you start" and "On scripts": the skill prepares its own Python environment
    with runtime.py before `run start`, every Python command uses that Python, and a refusal to
    prepare it is reported word for word; README.md asks only for Python 3.12 or later with venv
    and access to PyPI."""
    s = " ".join((SKILL / "SKILL.md").read_text(encoding="utf-8").split())
    readme = " ".join((SKILL / "README.md").read_text(encoding="utf-8").split())
    before = s.split("## Before you start", 1)[1].split(" ## ", 1)[0]
    need = [
        (before, "The host needs only Python 3.12 or later with its venv module, and access to PyPI the first time."),
        (before, "For analyze and interpret, before `run start`, run `python3 -I <skill>/scripts/runtime.py` as a step of its own."),
        (before, "so run it in the foreground with a long timeout, or as your own tracked background task."),
        (before, "Where it reports an error, give the user its report word for word and stop."),
        (s, "**Every Python command you run uses the Python that `runtime.py` prints**, inline commands included"),
        (s, "The guard runs the script with the skill's environment's Python"),
        (s, "Where the guard prints `MEMORY GUARD: cannot prepare the Python environment`, give the user its report word for word and stop."),
        (readme, "| **Python 3.12 or later** with its **venv** module, and access to **PyPI** the first time the skill runs | analyze and interpret |"),
        (readme, "The skill prepares its own Python environment, under `~/.symposium-metabolomics/runtime/`, the first time it runs"),
    ]
    missing = [phrase for text, phrase in need if phrase not in text]
    if before.index("scripts/runtime.py") > before.index("**Then run `/symposium run start"):
        missing.append("runtime.py comes before `run start`")
    if "pip install" in readme:
        missing.append("README.md asks the user to install Python libraries")
    return not missing, missing or "present"


def case_scripts_run_as_python3_use_the_standard_library_only():
    """SKILL.md, "On scripts": every script the documents run as `python3 -I <skill>/scripts/<script>`
    is one SKILL.md names as running as written, and imports only the standard library and the
    skill's own scripts; every other script runs through the guard, on the skill's environment."""
    import ast
    docs = [SKILL / "SKILL.md"] + sorted(REF.glob("*.md"))
    direct = set()
    for doc in docs:
        direct |= set(re.findall(r"python3 -I <skill>/scripts/(\w+\.py)", doc.read_text(encoding="utf-8")))
    skill = " ".join((SKILL / "SKILL.md").read_text(encoding="utf-8").split())
    named = ("`runtime.py`, `run_limited.py`, `check_stages.py`, `check_scan.py` and `closing.py` use the "
             "standard library only.")
    stated = set(re.findall(r"`(\w+\.py)`", named))
    own = {f.stem for f in (SKILL / "scripts").glob("*.py")}
    problems = []
    if named not in skill:
        problems.append("SKILL.md does not name the scripts that run as written")
    if direct != stated:
        problems.append(f"run as python3 -I {sorted(direct)}, named {sorted(stated)}")
    for name in sorted(direct):
        tree = ast.parse((SKILL / "scripts" / name).read_text(encoding="utf-8"))
        mods = {a.name.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
        mods |= {n.module.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module and n.level == 0}
        outside = sorted(m for m in mods if m not in sys.stdlib_module_names and m not in own)
        if outside:
            problems.append(f"{name} imports {outside}")
    return not problems, problems or sorted(direct)


# SKILL.md, "Choosing communities and goals": each call site's request, as the prose gives it
CALL_SITES = {
    "analyze.output": ("publish", "exactly_one", True, "none", None),
    "analyze.reuse": ("read", "one_or_more", False, "one_or_more", "analyze"),
    "interpret.analyses": ("read", "one_or_more", False, "one_or_more", "analyze"),
    "interpret.output": ("publish", "exactly_one", True, "none", None),
    "interpret.literature": ("read", "zero_or_more", False, "zero_or_more", "interpret"),
    "query.analyses": ("read", "zero_or_more", False, "zero_or_more", "analyze"),
    "query.interpretations": ("read", "zero_or_more", False, "zero_or_more", "interpret"),
}


def case_each_call_site_request_is_stated_as_json():
    """SKILL.md, "Choosing communities and goals": each call site's request is a JSON block naming
    its call site, this skill, its access, how many communities and goals it takes, and, where it
    reads goals, the mode they belong to; `interpret.literature` presets the output community."""
    skill = (SKILL / "SKILL.md").read_text(encoding="utf-8")
    section = skill.split("**Choosing communities and goals.**", 1)[1].split("\n## ", 1)[0]
    blocks = [json.loads(b) for b in re.findall(r"```json\n(.*?)```", section, re.S)]
    got = {b.get("call_site"): b for b in blocks}
    problems = []
    if sorted(got) != sorted(CALL_SITES) or len(blocks) != len(CALL_SITES):
        problems.append(f"call sites {sorted(got)}")
    for site, (access, communities, new, goals, mode) in CALL_SITES.items():
        b = got.get(site, {})
        want = {"skill": "symposium-metabolomics", "access": access, "communities": communities,
                "new_community": new, "goals_per_community": goals}
        wrong = {k: b.get(k) for k, v in want.items() if b.get(k) != v}
        if (b.get("goal_filter") or {}).get("mode") != mode:
            wrong["goal_filter"] = b.get("goal_filter")
        if not (isinstance(b.get("purpose"), str) and b["purpose"]):
            wrong["purpose"] = b.get("purpose")
        if wrong:
            problems.append(f"{site}: {wrong}")
    if len((got.get("interpret.literature") or {}).get("preset_communities") or []) != 1:
        problems.append("interpret.literature: one preset community")
    return not problems, problems or "every request as stated"


CASES = [
    ("REPORT.md closes publishing before the closing message, and keeps it out of it", case_report_order_closes_publishing_before_the_closing_message),
    ("nothing is published before the user confirms what leaves this machine", case_publishing_waits_for_what_leaves_this_machine),
    ("the review stop reads the review section in full first", case_review_stop_reads_the_review_section_first),
    ("a similar run is found by its goal's properties; its work is not opened", case_similar_run_is_found_by_its_properties_alone),
    ("the closing carries no report text; a correction after approval is approved first", case_closing_carries_no_report_text_and_publishes_what_was_approved),
    ("the closing names parked items only where the working file lists them", case_closing_names_parked_items_only_when_asked),
    ("the mode line is the first text, written before the next tool call where one came first", case_mode_line_is_the_first_text_even_after_a_tool_call),
    ("Symposium is found by invoking `/symposium --help`, not by a path search", case_symposium_is_found_by_invoking_it),
    ("the goal chooser is the only way to find a community or goal, after `run start`", case_goal_chooser_is_the_only_way_to_find_communities),
    ("a refused short name is corrected and `run start` run again", case_short_name_refused_is_corrected_and_run_again),
    ("scripts are kept in the run's `code/` folder and run through the memory guard", case_scripts_are_kept_in_the_run_code_folder),
    ("RECORD.md and REPORT.md state the types, the main report and genre", case_record_states_types_and_the_main_report),
    ("the closing is pasted from the record, freed line first; changes after approval are approved", case_closing_is_pasted_and_corrections_approved),
    ("approval time first, capture at every call site, UNTESTED, no report text in the conversation", case_approval_time_capture_state_and_full_closing),
    ("the minimum Symposium version, and the boilerplate that checks it", case_the_minimum_symposium_version_and_its_check),
    ("Python runs in the skill's own environment, prepared before `run start`", case_python_runs_in_the_skills_own_environment),
    ("scripts run as `python3 -I` are named, and use the standard library only", case_scripts_run_as_python3_use_the_standard_library_only),
    ("each call site's request is stated as JSON, with its access, communities and goals",
     case_each_call_site_request_is_stated_as_json),
]


def main():
    bad = 0
    for label, case in CASES:
        ok, detail = case()
        bad += not ok
        print(f"  [{'ok ' if ok else 'FAIL'}] {label}")
        if not ok:
            print(f"         {detail}")
    print(f"\n  skill: {len(CASES) - bad}/{len(CASES)}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
