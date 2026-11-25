"""The rules the skill's prose states, checked against gold's own tables in `rehearsal/gold/`:
each case applies a rule as INTERPRET.md or ANALYZE.md words it and gets gold's numbers. This
checks that the wording reproduces gold; whether a session follows it is what a live run checks.
`criteria.py` (also run by `make test`) checks the analysis rules on the real inputs.

    python3 rehearsal/test_rules.py

Standard library only; exits 0 when every case passes.
"""

import csv
import json
import math
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
PART1 = HERE / "gold" / "handoff_part1_v3" / "tables"
PART2 = HERE / "gold" / "handoff_part2_v3" / "tables_v3"


def rows(path):
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return math.nan


PATTERNS = rows(PART2 / "pattern_metrics_v1.csv")


def tier(perm_p, comp_p, members_q05):
    """INTERPRET.md, "Evidence Tiers Beyond FDR": a pattern's tier, first row that applies."""
    if perm_p < 0.05 and comp_p < 0.05 and members_q05 >= 1:
        return "Established"
    if perm_p < 0.1 or comp_p < 0.1:
        return "Family/class trend"
    return "No evidence beyond noise"


def case_pattern_tiers():
    """Evidence Tiers Beyond FDR: the tier rule gives gold's tier for every pattern."""
    wrong = [(r["pid"], tier(num(r["perm_p"]), num(r["comp_p"]), num(r["n_indiv_q05"])), r["tier"])
             for r in PATTERNS
             if not r["tier"].startswith(tier(num(r["perm_p"]), num(r["comp_p"]), num(r["n_indiv_q05"])))]
    return not wrong and len(PATTERNS) == 22, wrong or f"{len(PATTERNS)} of 22"


def case_score_is_mean_effect():
    """The two set tests: a pattern's reported effect is the mean of its members' baseline log2
    fold changes; the self-contained test uses 2,000 shuffles. (The score tested, the mean t, and
    the competitive test need the sample-level table, which the fixture does not hold.)"""
    off = [r["pid"] for r in PATTERNS if abs(num(r["mean_log2FC"]) - num(r["FC_baseline"])) > 1e-9]
    meta = json.loads((PART2 / "set_tests_meta.json").read_text())
    return not off and meta["n_perm"] == 2000, {"off": off, "n_perm": meta["n_perm"]}


def case_counted_over_unfiltered_members():
    """Which features are counted: all testable unfiltered members, the retained count beside
    them; members lower and higher counted over all members."""
    p1 = next(r for r in PATTERNS if r["pid"] == "P1")
    beside = all(num(r["n_retained"]) <= num(r["n_members"]) for r in PATTERNS)
    removed_counted = any(num(r["n_retained"]) < num(r["n_members"]) for r in PATTERNS)
    counts = all(num(r["n_lower"]) + num(r["n_higher"]) <= num(r["n_members"]) for r in PATTERNS)
    ok = beside and removed_counted and counts and (num(p1["n_members"]), num(p1["n_retained"])) == (153, 121)
    return ok, (p1["n_members"], p1["n_retained"])


def case_msms_limit_not_on_set_statistics():
    """Intake: the MS/MS limit is not applied to set statistics; the all-feature pattern counts
    every testable feature, more than the analysis's MS/MS features."""
    gold = json.loads((HERE / "gold-facts.json").read_text())["analyze"]
    p22 = next(r for r in PATTERNS if r["pid"] == "P22")
    n_testable = json.loads((PART2 / "set_tests_meta.json").read_text())["n_testable"]
    ms2 = gold["network_summary"]["ms2_features"]
    return num(p22["n_members"]) == n_testable > ms2, (p22["n_members"], n_testable, ms2)


def case_balance_score_at_baseline():
    """Class Balance Score, Statistics: rank-sum on one sample per person at baseline; Cliff's
    delta from those samples is gold's, with 32 and 39 per group; B to D use 200 shuffles at most."""
    base = [r for r in rows(PART2 / "bile_acid_balance_scores_per_sample_v1.csv") if r["time_point"] == "baseline"]
    y = [num(r["balance_A_ln_ratio"]) for r in base if r["surg"] == "1"]
    n = [num(r["balance_A_ln_ratio"]) for r in base if r["surg"] == "0"]
    delta = sum((a > b) - (a < b) for a in y for b in n) / (len(y) * len(n))
    variants = {r["variant"][0]: r for r in rows(PART2 / "bile_acid_balance_variants_v1.csv")}
    a_delta = num(variants["A"]["cliffs_delta"])
    shuffles = [num(variants[v]["n_perm"]) for v in "BCD"]
    # selection-sensitive: A has p >= 0.05 and a VIP variant (C or D) permutation p < 0.05
    sensitive = num(variants["A"]["naive_p"]) >= 0.05 and min(num(variants[v]["perm_p"]) for v in "CD") < 0.05
    ok = (len(y), len(n)) == (32, 39) and abs(delta - a_delta) < 1e-9 and max(shuffles) <= 200 and not sensitive
    return ok, {"n": (len(y), len(n)), "delta": round(delta, 3), "shuffles": shuffles}


def case_filter_loss_notable():
    """Filter-Loss Review (and ANALYZE.md, "Assess"): notable is the volcano cut-off on the
    baseline result, or an annotated feature removed by the blank filter; gold's 30 and 37."""
    r = rows(PART1 / "removed_feature_flags_v3.csv")
    signal = [x for x in r if num(x["baseline_p_raw"]) < 0.05 and abs(num(x["baseline_log2FC_surg_vs_none"])) >= 0.58]
    blank = [x for x in r if x["annotation"] and "blank" in x["removed_by"]]
    gold_signal = sum("exploratory baseline signal" in x["flag_reason"] for x in r)
    gold_blank = sum("annotated feature removed by blank" in x["flag_reason"] for x in r)
    return (len(signal), len(blank)) == (gold_signal, gold_blank) == (30, 37), (len(signal), len(blank))


def case_no_q_across_patterns():
    """Which features are counted: patterns carry raw p; no q is computed across patterns."""
    cols = [c for c in PATTERNS[0] if c.endswith("_q") or c.startswith("q_") or c in ("q", "set_q")]
    return not cols, cols or "no set-level q"


CASES = [
    ("a pattern's tier follows from its two set tests and its members' q", case_pattern_tiers),
    ("a pattern's effect is the mean of its members' log2 fold changes; 2,000 shuffles", case_score_is_mean_effect),
    ("a pattern is counted over all its unfiltered members, retained beside", case_counted_over_unfiltered_members),
    ("the MS/MS limit is not applied to set statistics", case_msms_limit_not_on_set_statistics),
    ("the balance score is tested at baseline, one sample per person", case_balance_score_at_baseline),
    ("a removed feature is notable on the volcano cut-off or as an annotated blank loss", case_filter_loss_notable),
    ("no q across patterns", case_no_q_across_patterns),
]


def main():
    bad = 0
    for label, case in CASES:
        ok, detail = case()
        bad += not ok
        print(f"  [{'ok ' if ok else 'FAIL'}] {label}")
        if not ok:
            print(f"         {detail}")
    print(f"\n  rules: {len(CASES) - bad}/{len(CASES)}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
