"""Tests of scripts/check_scan.py: it passes a whole pattern scan and names each table, column,
level, tier and set-test value that is missing or not one INTERPRET.md gives, and each row the two
records (`class_levels.csv`, `study_search.csv`) lack or hold malformed.

    python3 -I tests/test_check_scan.py

Each case writes a run folder with the scan's two tables, and for the records its two records,
built from the names INTERPRET.md gives, then changes one thing. Standard library only; exits 0 when every case passes.
"""

import csv
import pathlib
import sys
import tempfile

SKILL = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SKILL / "scripts"))
import check_scan  # noqa: E402

INTERPRET_MD = (SKILL / "reference" / "INTERPRET.md").read_text(encoding="utf-8")
COLUMNS = check_scan.columns(INTERPRET_MD)
LEVELS = check_scan.levels(INTERPRET_MD)
TIERS = check_scan.tiers(INTERPRET_MD)
FEATURE_TIERS = check_scan.tiers(INTERPRET_MD, "For a single feature")
ROUTES = check_scan.routes(INTERPRET_MD)
SUB = LEVELS[1:4]


def row(**over):
    r = {c: "" for c in COLUMNS["patterns.csv"]}
    r.update(pattern_id="P1", theme="bile acids", title="Primary bile acids higher", members="51", lower="12",
             higher="39", mean_log2fc="1.2", level="Sub-class by origin or function", self_contained_p="0.001",
             competitive_p="0.0004", tier="Established", tag="OBSERVED", verdict="pursue", meaning="m")
    r.update(over)
    return r


def run(rows=None, drop_table=None, drop_column=None):
    """A run folder with the scan's tables; returns check_scan's faults."""
    d = pathlib.Path(tempfile.mkdtemp())
    rows = [row()] if rows is None else rows
    cols = [c for c in COLUMNS["patterns.csv"] if c != drop_column]
    if drop_table != "patterns.csv":
        with (d / "patterns.csv").open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
            w.writeheader()
            w.writerows(rows)
    if drop_table != "pattern_members.csv":
        (d / "pattern_members.csv").write_text("pattern_id,row_id\nP1,15\n", encoding="utf-8")
    return check_scan.check(d, INTERPRET_MD)


# ---- the records: a Broad class P1 (Established), its origin sub-class P2, a feature P3 ----

def scan_rows():
    return [row(pattern_id="P1", title="Bile acids", level="Broad class", members="3"),
            row(pattern_id="P2", title="Primary bile acids", level="Sub-class by origin or function", members="2",
                self_contained_p="", competitive_p=""),
            row(pattern_id="P3", title="Cholic acid", level="Individual features", members="1",
                self_contained_p="", competitive_p="", tier="Established statistically")]


MEMBERS = [("P1", "15"), ("P1", "16"), ("P1", "17"), ("P2", "15"), ("P2", "16"), ("P3", "15")]


def level_rows():
    tested = {"class": "Bile acids", "class_pattern": "P1", "level": "Sub-class by origin or function",
              "status": "tested", "pattern_ids": "P2", "definition": "primary: host-made cholic and chenodeoxycholic",
              "reason": ""}
    na = [{"class": "Bile acids", "class_pattern": "P1", "level": lv, "status": "not applicable", "pattern_ids": "",
           "definition": "", "reason": "too few members to split"} for lv in SUB[:2]]
    return na + [tested]


def search_rows():
    return [{"route": r, "query": f"{r} terms", "searched_in": "web search", "result": "none", "reason": ""}
            for r in ROUTES]


def write(path, rows, fields):
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def scan(patterns=None, members=None, levels=None, searches=None):
    """A run folder with both tables and both records (None for a record leaves its file out, [] writes
    it empty); returns every fault check_scan's main would print."""
    d = pathlib.Path(tempfile.mkdtemp())
    write(d / "patterns.csv", scan_rows() if patterns is None else patterns, COLUMNS["patterns.csv"])
    write(d / "pattern_members.csv", [{"pattern_id": a, "row_id": b} for a, b in (members or MEMBERS)],
          ["pattern_id", "row_id"])
    if levels is not False:
        write(d / "class_levels.csv", level_rows() if levels is None else levels,
              ["class", "class_pattern", "level", "status", "pattern_ids", "definition", "reason"])
    if searches is not False:
        write(d / "study_search.csv", search_rows() if searches is None else searches,
              ["route", "query", "searched_in", "result", "reason"])
    return check_scan.check(d, INTERPRET_MD) + check_scan.record_faults(d, INTERPRET_MD)


def with_level(change, i=-1):
    rows = level_rows()
    rows[i].update(change)
    return rows


def case_the_names_are_read_from_interpret_md():
    ok = (LEVELS == ["Broad class", "Sub-class by chain length or size", "Sub-class by modification",
                     "Sub-class by origin or function", "Molecular family or network component", "Individual features"]
          and TIERS == ["Established", "Family or class trend", "No evidence beyond noise"]
          and {"level", "self_contained_p", "competitive_p", "tier"} <= set(COLUMNS["patterns.csv"])
          and COLUMNS["pattern_members.csv"] == ["pattern_id", "row_id"]
          and FEATURE_TIERS == ["Established statistically", "Nominal feature signal"]
          and ROUTES == ["Accession", "Repository title and lab", "Cohort or study", "PubMed",
                         "Repositories, theses and preprints"])
    return ok, (LEVELS, TIERS, COLUMNS, FEATURE_TIERS, ROUTES)


def case_a_whole_scan_is_complete():
    rows = [row(), row(pattern_id="P2", level="none", tier="", self_contained_p="", competitive_p=""),
            row(pattern_id="P3", level="BROAD  class", tier="family or class trend")]
    f = run(rows)
    return f == [], f


def case_a_missing_table_is_named():
    a, b = run(drop_table="patterns.csv"), run(drop_table="pattern_members.csv")
    return any("patterns.csv: not in the run folder" in x for x in a) and \
        any("pattern_members.csv: not in the run folder" in x for x in b), (a, b)


def case_a_missing_column_is_named():
    f = run(drop_column="competitive_p")
    return any("lacks the columns competitive_p" in x for x in f), f


def case_an_unknown_level_is_named():
    f = run([row(level="class (rule-based fine class)")])
    return any('level "class (rule-based fine class)"' in x and "Multi-Level Class Analysis" in x for x in f), f


def case_an_unknown_or_decorated_tier_is_named():
    f = run([row(tier="Established (set test and member q<0.05)"), row(pattern_id="P2", tier="Nominal")])
    return sum("Evidence Tiers Beyond FDR" in x and "tier" in x for x in f) == 2, f


def case_a_set_test_not_run_is_named():
    f = run([row(competitive_p="not run")])
    return any("P1: self_contained_p" in x and "both set tests" in x for x in f), f


def case_one_p_value_given_alone_is_named():
    f = run([row(competitive_p=""), row(pattern_id="P2", members="2", self_contained_p="0.2", competitive_p="")])
    return sum("self_contained_p" in x for x in f) == 2, f


def case_empty_p_values_need_fewer_than_three_members():
    few = run([row(members="2", self_contained_p="", competitive_p="")])
    many = run([row(members="3", self_contained_p="", competitive_p="")])
    return few == [] and any("self_contained_p" in x for x in many), (few, many)


def case_a_p_value_outside_0_to_1_is_named():
    f = run([row(self_contained_p="1.5")])
    return any("self_contained_p" in x for x in f), f


def case_an_unknown_level_still_has_its_tier_and_p_values_named():
    f = run([row(level="class", tier="Nominal", competitive_p="not run")])
    return len(f) == 3, f


def case_a_whole_scan_with_both_records_is_complete():
    f = scan()
    return f == [], f


def case_an_individual_feature_takes_a_single_feature_tier():
    good = scan()
    rows = scan_rows()
    rows[2]["tier"] = "Established"
    bad = scan(rows)
    return good == [] and any("P3" in x and "single-feature tiers" in x for x in bad), (good, bad)


def case_not_applicable_with_a_reason_passes_at_any_level():
    rows = [{"class": "Bile acids", "class_pattern": "P1", "level": lv, "status": "not applicable",
             "pattern_ids": "", "definition": "", "reason": "the class is not split this way here"} for lv in SUB]
    f = scan(levels=rows)
    return f == [], f


def case_a_missing_class_levels_file_is_named():
    f = scan(levels=False)
    return any("class_levels.csv: not in the run folder" in x for x in f), f


def case_a_class_in_scope_missing_a_level_is_named():
    f = scan(levels=level_rows()[1:])
    return any(f'P1 (Bile acids, Established) has no row for "{SUB[0]}"' in x for x in f), f


def case_a_class_not_in_scope_needs_no_rows():
    rows = scan_rows()
    rows[0]["tier"] = TIERS[2]
    f = scan(rows, levels=[])
    return f == [], f


def case_not_applicable_without_a_reason_is_named():
    f = scan(levels=with_level({"reason": ""}, 0))
    return any("not applicable without a reason" in x for x in f), f


def case_tested_without_a_definition_is_named():
    f = scan(levels=with_level({"definition": ""}))
    return any("tested without a definition" in x for x in f), f


def case_tested_with_no_patterns_is_named():
    f = scan(levels=with_level({"pattern_ids": ""}))
    return any("tested with no pattern_ids" in x for x in f), f


def case_an_unknown_pattern_is_named():
    f = scan(levels=with_level({"pattern_ids": "P2; P9"}))
    return any("pattern P9 is not in patterns.csv" in x for x in f), f


def case_a_pattern_at_another_level_is_named():
    f = scan(levels=with_level({"pattern_ids": "P1"}))
    return any('pattern P1 is at level "Broad class"' in x for x in f), f


def case_a_member_outside_the_class_is_named():
    f = scan(members=MEMBERS + [("P2", "99")])
    return any("pattern P2 has members outside its class's set P1" in x for x in f), f


def case_an_unknown_record_level_or_status_is_named():
    a = scan(levels=level_rows() + [dict(level_rows()[0], level="Broad class")])
    b = scan(levels=with_level({"status": "skipped"}, 0))
    return any("the level is not one of" in x for x in a) and \
        any('status "skipped" is not tested or not applicable' in x for x in b), (a, b)


def case_a_missing_study_search_file_is_named():
    f = scan(searches=False)
    return any("study_search.csv: not in the run folder" in x for x in f), f


def case_a_missing_route_is_named():
    f = scan(searches=[r for r in search_rows() if r["route"] != "Cohort or study"])
    return f == ['study_search.csv: no row for the route "Cohort or study" ("Literature Interrogation")'], f


def case_a_route_without_a_query_needs_a_reason():
    rows = search_rows()
    rows[3].update(query="not available", result="", reason="")
    bad = scan(searches=rows)
    rows[3]["reason"] = "PubMed answered no automated request"
    good = scan(searches=rows)
    return good == [] and any('"PubMed" has no query and no reason' in x for x in bad), (good, bad)


def case_a_query_with_no_result_is_named():
    rows = search_rows()
    rows[0]["result"] = ""
    f = scan(searches=rows)
    return any('"Accession" has no result' in x for x in f), f


CASES = [
    ("the columns, levels and tiers are read from INTERPRET.md", case_the_names_are_read_from_interpret_md),
    ("a whole scan is complete, case and spacing aside", case_a_whole_scan_is_complete),
    ("a missing table is named", case_a_missing_table_is_named),
    ("a missing column is named", case_a_missing_column_is_named),
    ("an unknown level is named, with the section's levels", case_an_unknown_level_is_named),
    ("an unknown or decorated tier is named", case_an_unknown_or_decorated_tier_is_named),
    ("a set test that was not run is named", case_a_set_test_not_run_is_named),
    ("one p value given without the other is named", case_one_p_value_given_alone_is_named),
    ("p values are left empty only for fewer than 3 members", case_empty_p_values_need_fewer_than_three_members),
    ("a p value outside 0 to 1 is named", case_a_p_value_outside_0_to_1_is_named),
    ("a row's faults are all named at once", case_an_unknown_level_still_has_its_tier_and_p_values_named),
    ("a whole scan with both records is complete", case_a_whole_scan_with_both_records_is_complete),
    ("an individual feature takes a single-feature tier, its p values empty",
     case_an_individual_feature_takes_a_single_feature_tier),
    ("not applicable with a reason passes at any level", case_not_applicable_with_a_reason_passes_at_any_level),
    ("a missing class_levels.csv is named", case_a_missing_class_levels_file_is_named),
    ("a class in scope missing a level is named", case_a_class_in_scope_missing_a_level_is_named),
    ("a class whose Broad class tier is no signal needs no rows", case_a_class_not_in_scope_needs_no_rows),
    ("not applicable without a reason is named", case_not_applicable_without_a_reason_is_named),
    ("tested without a definition is named", case_tested_without_a_definition_is_named),
    ("tested with no patterns is named", case_tested_with_no_patterns_is_named),
    ("an unknown pattern is named", case_an_unknown_pattern_is_named),
    ("a pattern at another level is named", case_a_pattern_at_another_level_is_named),
    ("a member outside the class's set is named", case_a_member_outside_the_class_is_named),
    ("an unknown level or status in the record is named", case_an_unknown_record_level_or_status_is_named),
    ("a missing study_search.csv is named", case_a_missing_study_search_file_is_named),
    ("a missing route is named", case_a_missing_route_is_named),
    ("a route with no query needs a reason", case_a_route_without_a_query_needs_a_reason),
    ("a query with no result is named", case_a_query_with_no_result_is_named),
]


def main():
    ok = 0
    for label, fn in CASES:
        good, detail = fn()
        ok += good
        print(f"  [{'ok ' if good else 'FAIL'}] {label}")
        if not good:
            print(f"         {detail}")
    print(f"\n  check_scan.py: {ok}/{len(CASES)}")
    return 0 if ok == len(CASES) else 1


if __name__ == "__main__":
    sys.exit(main())
