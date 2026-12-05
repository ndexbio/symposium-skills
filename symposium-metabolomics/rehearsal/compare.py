#!/usr/bin/env python3
"""Print the rehearsal's assertion table for one run, against the gold facts.

    compare.py <run facts.json> [--per-feature <run per-feature.csv>] [--mode analyze|interpret|both]
               [--science-only]
               [--gold gold-facts.json] [--gold-per-feature gold-per-feature.csv]
               [--variation variation.json]

`<run facts.json>` is what `extract_record.py` writes for a run of this skill (or what
`extract_local.py` writes for a run of the skill this one was built from). Each row is one of:

    exact      a departure is a regression
    tolerance  passes within the band `variation.json` records
    judged     printed with what both sides hold, for a person to read against the rubric

Exit code 0 when every exact and tolerance row passes. Judged rows never fail the run.
Needs only the standard library.
"""

import argparse
import csv
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent


# a source by any identifier it is cited by: PubMed ID, PMC ID, DOI or location. The cohort's own
# published study is one INTERPRET.md, "Literature Interrogation", has every run search for first;
# the BilR paper both gold runs found by searching, so whether a run finds it is judged
COHORT_PAPER = ("the published study of this cohort (UCSD surgery study)",
                ("03r944h7", "10.1093/ibd/izaa262", "33026068", "pmc8047854"))
BILR_PAPER = ("bilirubin reductase (BilR), Nature Microbiology 2024",
              ("38172624", "10.1038/s41564-023-01549-x", "pmc10769871"))


def cites(urls, source):
    """Whether any cited source carries one of the source's identifiers."""
    rref = {str(u).rstrip("/").lower() for u in urls}
    return any(i.lower() in u for i in source[1] for u in rref)


def load(path):
    return json.loads(pathlib.Path(path).read_text(encoding="utf-8"))


def numbers(d):
    """The numeric values of a flat or one-level-nested mapping, in a stable order, with row and
    column labels dropped: two runs name their rows differently and count the same things."""
    out = []
    if d is None:
        return out
    for v in d.values():
        if isinstance(v, dict):
            out.extend(x for x in v.values() if isinstance(x, (int, float)) and not isinstance(x, bool))
        elif isinstance(v, (int, float)) and not isinstance(v, bool):
            out.append(v)
    return out


def first_numbers(d, n):
    return numbers(d)[:n]


def within(a, b, frac):
    if a is None or b is None:
        return False
    return abs(a - b) <= frac * max(abs(a), abs(b), 1)


def ranks(xs):
    order = sorted(range(len(xs)), key=lambda i: xs[i])
    r = [0.0] * len(xs)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and xs[order[j + 1]] == xs[order[i]]:
            j += 1
        for k in range(i, j + 1):
            r[order[k]] = (i + j) / 2.0
        i = j + 1
    return r


def spearman(xs, ys):
    if len(xs) < 3:
        return None
    rx, ry = ranks(xs), ranks(ys)
    mx, my = sum(rx) / len(rx), sum(ry) / len(ry)
    num = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    den = (sum((a - mx) ** 2 for a in rx) * sum((b - my) ** 2 for b in ry)) ** 0.5
    return num / den if den else None


def read_pf(path):
    out = {}
    if not path or not pathlib.Path(path).is_file():
        return out
    with open(path, encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            try:
                out[str(r["row_id"]).split(".")[0]] = (float(r["baseline_log2FC"]), float(r["baseline_q"]))
            except (KeyError, ValueError):
                continue
    return out


class Table:
    def __init__(self):
        self.rows = []

    def add(self, mode, group, kind, ok, gold, run, note=""):
        self.rows.append((mode, group, kind, ok, gold, run, note))

    def exact(self, mode, group, gold, run, note=""):
        self.add(mode, group, "exact", gold == run and gold is not None, gold, run, note)

    def tol(self, mode, group, ok, gold, run, note=""):
        self.add(mode, group, "tolerance", bool(ok), gold, run, note)

    def judged(self, mode, group, gold, run, note=""):
        self.add(mode, group, "judged", None, gold, run, note)

    def show(self, modes):
        failed = 0
        print(f"{'':4} {'mode':9} {'kind':9} group")
        for mode, group, kind, ok, gold, run, note in self.rows:
            if mode not in modes and mode != "both":
                continue
            mark = "  ? " if ok is None else ("PASS" if ok else "FAIL")
            if ok is False:
                failed += 1
            print(f"{mark} {mode:9} {kind:9} {group}")
            if ok is not True:
                print(f"       gold: {str(gold)[:300]}")
                print(f"       run : {str(run)[:300]}")
            if note:
                print(f"       {note}")
        print()
        print(f"{failed} failing; judged rows (?) are read by a person against REHEARSAL.md")
        return failed


def run_state_rows(t, mode, rs, retention=(14, 21)):
    """The run's folder, as RUNS.md, PUBLISHING_RUNS.md and GOAL_CHOOSER.md set out."""
    t.add(mode, f"Run state: run.json carries every base field, with retention {retention[0]} and {retention[1]}",
          "exact", not rs["missing_base_fields"] and list(rs["retention"]) == list(retention),
          f"every base field; {list(retention)}", {"missing": rs["missing_base_fields"], "retention": rs["retention"]})
    pub = rs.get("publishing") or {}
    t.add(mode, "Run state: publishing.json names the skill, the community, the goal published and the gate, "
          "with active_step finished", "exact", not rs["publishing_faults"] and pub.get("active_step") == "finished",
          "every field; finished", {"faults": rs["publishing_faults"], "publishing": pub or None})
    bad = {site: v for site, v in rs["goal_chooser"].items()
           if v["faults"] or v["status"] != "captured" or v.get("captured") is False}
    t.add(mode, "Goal chooser: each call site has a valid request and a valid, captured response, "
          "and the session ran `goal-chooser capture` for it", "exact",
          not bad, sorted(rs["goal_chooser"]), bad or "all valid")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("run")
    ap.add_argument("--per-feature")
    ap.add_argument("--mode", default="both", choices=["analyze", "interpret", "both"])
    ap.add_argument("--gold", default=str(HERE / "gold-facts.json"))
    ap.add_argument("--gold-per-feature", default=str(HERE / "gold-per-feature.csv"))
    ap.add_argument("--variation", default=str(HERE / "variation.json"))
    ap.add_argument("--science-only", action="store_true",
                    help="leave out the rows only a Symposium record can answer (for a run of the original skill)")
    a = ap.parse_args()

    G, R = load(a.gold), load(a.run)
    g, r = G["analyze"], R.get("analyze", {})
    t = Table()

    # ------------------------------------------------------------------ analyze: inputs
    gi = {i["file_name"]: i for i in (g["inputs"] or []) if i.get("sha256") and i.get("used")
          and not i["file_name"].startswith("input_prompt") and not i["file_name"].endswith(".html")
          # the network can be built from the pairs list and the feature table, so the GraphML
          # files are not required; an input that holds no data is not required either
          and not i["file_name"].endswith(".graphml") and (i.get("size_bytes") or 0) >= 100}
    ri = {i.get("sha256"): i for i in (r.get("inputs") or [])}
    missing = [n for n, i in gi.items() if i["sha256"] not in ri]
    # a task's status page is rendered afresh on each request, so its digest is not asserted
    t.add("analyze", "Inputs: every input the gold run used is imported with the same digest", "exact",
          not missing, sorted(gi), f"missing: {missing}" if missing else "all present")
    unused = {i["sha256"] for i in (g["inputs"] or []) if i.get("sha256") and not i.get("used")}
    extra = [i.get("file_name") for i in (r.get("inputs") or []) if i.get("sha256") in unused and i.get("used", True)]
    t.judged("analyze", "Inputs: nothing fetched and unused is imported", "gap-fill report and task library hits unused",
             f"imported from that set: {extra or 'none'}",
             "the gold re-run used the gap-fill report, so its use is not by itself a regression")

    # ------------------------------------------------------------------ analyze: counts
    gf, rf = g["filter_counts"] or {}, r.get("filter_counts") or {}
    t.exact("analyze", "Counts: features in", gf.get("features_in"), rf.get("features_in"))
    gfinal = (g.get("per_feature") or {}).get("features")
    rfinal = (r.get("per_feature") or {}).get("features")
    t.tol("analyze", "Counts: features retained, within 1%", within(gfinal, rfinal, 0.01), gfinal, rfinal)
    t.judged("analyze", "Add-back: the user's rule applied to the flagged features (the count is not compared)",
             f"{gf.get('added_back')} added back from the gold review's flagged list", f"{rf.get('added_back')} added back")
    t.exact("analyze", "Counts: merge candidates", g.get("feature_merge_candidates"), r.get("feature_merge_candidates"))
    t.exact("analyze", "Counts: merges applied", g.get("feature_merge_map_rows"), r.get("feature_merge_map_rows"))

    # ------------------------------------------------------------------ analyze: batch, normalization
    gb = (g.get("batch_correction_check") or {}).get("status")
    rb = (r.get("batch_correction_check") or {}).get("status")
    if rb is None:
        t.judged("analyze", "Batch correction: the check reports correction not possible", gb, "no check summary found in the run's facts")
    else:
        t.add("analyze", "Batch correction: the check reports correction not possible", "exact",
              "not possible" in str(rb).lower(), gb, rb)
    t.judged("analyze", "Normalization applied is sum (TIC)", "sum (TIC), scaled to the median; rCLR as sensitivity",
             r.get("normalization") or "read it from the normalization Analysis's procedure")

    # ------------------------------------------------------------------ analyze: statistics
    gp, rp = g.get("per_feature") or {}, r.get("per_feature") or {}
    t.tol("analyze", "Statistics: baseline hits at q < 0.05, within 5%", within(gp.get("q_lt_0.05"), rp.get("q_lt_0.05"), 0.05),
          gp.get("q_lt_0.05"), rp.get("q_lt_0.05"))
    for k, label in (("lower_in_surgery_at_q05", "lower with surgery"), ("higher_in_surgery_at_q05", "higher with surgery")):
        t.tol("analyze", f"Statistics: hits {label}, within 5%", within(gp.get(k), rp.get(k), 0.05), gp.get(k), rp.get(k))
    A, B = read_pf(a.gold_per_feature), read_pf(a.per_feature)
    common = sorted(set(A) & set(B))
    if common:
        rho_fc = spearman([A[k][0] for k in common], [B[k][0] for k in common])
        rho_q = spearman([A[k][1] for k in common], [B[k][1] for k in common])
        sa, sb = {k for k in A if A[k][1] < 0.05}, {k for k in B if B[k][1] < 0.05}
        jac = len(sa & sb) / len(sa | sb) if sa | sb else None
        both = sa & sb
        sign = sum((A[k][0] > 0) == (B[k][0] > 0) for k in both) / len(both) if both else None
        t.tol("analyze", "Statistics: per-feature effect size rank-correlates at 0.99 or more", rho_fc is not None and rho_fc >= 0.99,
              ">= 0.99", None if rho_fc is None else round(rho_fc, 4), f"{len(common)} features in common")
        t.tol("analyze", "Statistics: per-feature q rank-correlates at 0.99 or more", rho_q is not None and rho_q >= 0.99,
              ">= 0.99", None if rho_q is None else round(rho_q, 4))
        t.tol("analyze", "Statistics: baseline hits overlap gold at Jaccard 0.90 or more", jac is not None and jac >= 0.90,
              ">= 0.90", None if jac is None else round(jac, 3))
        t.tol("analyze", "Statistics: direction agrees for 99% or more of shared hits", sign is not None and sign >= 0.99,
              ">= 0.99", None if sign is None else round(sign, 4))
    else:
        t.tol("analyze", "Statistics: per-feature table compared with gold", False, f"{len(A)} features", "no per-feature table given or no feature in common")
    # the interaction count at q < 0.05 sits on a step-up cliff (gold's 16th feature has q 0.049,
    # the next ones 0.05-0.06), so the features are compared, not the count
    gi, ri = gp.get("interaction") or {}, rp.get("interaction") or {}
    rid = lambda x: str(x).strip().removesuffix(".0")
    top = {rid(f["row_id"]): f["sign"] for f in ri.get("top20") or []}
    agree = [f["row_id"] for f in gi.get("features_q05") or [] if top.get(rid(f["row_id"])) == f["sign"]]
    t.tol("analyze", "Statistics: of gold's 16 interaction features, 14 or more are among the run's 20 smallest "
          "interaction p-values, with the same direction", len(agree) >= 14 if top else False,
          f"{len(gi.get('features_q05') or [])} features at q < 0.05",
          f"{len(agree)} of them in the run's top 20 (run's count at q < 0.05: {ri.get('q_lt_0.05')})" if top
          else "no interaction p and beta columns in the run's results table")

    # ------------------------------------------------------------------ analyze: detection, network
    gd = sorted(v["features"] for v in (g["detection_rate_bins"] or {}).values())
    rd = sorted(first_numbers({k: v}, 1)[0] if isinstance(v, dict) and first_numbers({k: v}, 1) else v
                for k, v in (r.get("detection_rate_bins") or {}).items()
                if isinstance(v, (int, float)) or (isinstance(v, dict) and "features" in v))
    rd = sorted(v["features"] if isinstance(v, dict) else v for v in (r.get("detection_rate_bins") or {}).values()
                if isinstance(v, (int, float)) or (isinstance(v, dict) and "features" in v))
    t.exact("analyze", "Detection rate: feature count in every bin", gd, rd)
    gn = g["network_summary"] or {}
    want = sorted(gn[k] for k in ("nodes", "edges", "families", "singletons", "ms2_features", "largest_family"))
    have = numbers(r.get("network_summary"))
    t.add("analyze", "Network: nodes, edges, families, singletons, MS/MS features, largest family", "exact",
          all(w in have for w in want), want, sorted(set(have) & set(want)))
    t.exact("analyze", "Network: family-size bins", sorted(numbers(g["network_family_sizes"])), sorted(numbers(r.get("network_family_sizes"))))
    # the inventory's own rows, not its totals: a run may put the totals elsewhere. Labels are worded
    # differently run to run, so the edge counts are compared, one label each.
    def inventory(d):
        out = []
        for k, v in (d or {}).items():
            if "total" in str(k).lower():
                continue
            e = v.get("edges") if isinstance(v, dict) else v
            if isinstance(e, (int, float)):
                out.append(e)
        return sorted(out)
    gdm, rdm = inventory(g["network_delta_masses"]), inventory(r.get("network_delta_masses"))
    left, shared = list(rdm), 0
    for e in gdm:
        if e in left:
            left.remove(e)
            shared += 1
    t.add("analyze", "Network: delta-mass edge counts (all but one of gold's labels matched)", "exact",
          shared >= len(gdm) - 1, f"{len(gdm)} labels", f"{len(rdm)} labels, {shared} matched by edge count")
    gc, rc = set(g["compound_class_composition"] or {}), set(r.get("compound_class_composition") or {})
    t.add("analyze", "Compound classes: the same class scheme (counts are not asserted)", "exact",
          bool(rc) and len(gc & rc) >= 0.9 * len(gc), f"{len(gc)} classes", f"{len(rc)} classes, {len(gc & rc)} shared names")

    # ------------------------------------------------------------------ analyze: record shape
    if "record_shape_missing" in r:
        miss = r["record_shape_missing"]
        t.add("analyze", "Record shape: every artifact, property and column reference/RECORD.md requires", "exact",
              not miss, "nothing missing", f"{len(miss)} missing: {miss[:12]}")

    # ------------------------------------------------------------------ analyze: judged
    t.judged("analyze", "Decisions: every decision in answers.md is stated in an Analysis procedure, with its parameters",
             f"{len(g['decisions'] or [])} decision rows in the gold logs", f"{len(r.get('procedures') or [])} Analysis procedures in the run")
    if "tenet" in r:  # a run read from a record; the gold run is a local folder
        ta = r.get("tenet") or {}
        t.add("analyze", "One goal: Symposium's check-goal passes for the run's goal", "exact",
              ta.get("ok") is True and bool(ta.get("owned")), "ok", ta or "not found")
    if r.get("run_state"):  # a run whose folder files were given
        run_state_rows(t, "analyze", r["run_state"])
    if "first_text" in r:
        ft = r.get("first_text") or ""
        t.add("analyze", "Mode line: the session's first text begins `Starting analyze:`", "exact",
              ft.startswith("Starting analyze:"), "Starting analyze: …", ft[:120] or "no first text")
    t.judged("analyze", "Activation: the first prompt starts analyze only, and closes offering interpretation",
             "see REHEARSAL.md", "read the session's first and last messages")

    # ------------------------------------------------------------------ interpret
    gi_, ri_ = G["interpret"], R.get("interpret", {})
    themes = ["bile acids split by microbial processing (primary/conjugated higher, secondary lower)", "urobilinoids lower",
              "acylcarnitines higher", "N-acyl lipids differ", "fewer features detected per sample",
              "over time inconclusive: time and plate confounded"]
    t.judged("interpret", "Themes: each of the six gold themes is a finding with the same direction", themes,
             [f.get("claim") or f.get("title") for f in (ri_.get("findings") or [])])
    t.judged("interpret", "Findings: each gold hypothesis has a finding making the same claim at the same confidence",
             [h.get("title") for h in (gi_.get("hypotheses") or [])], [f.get("title") for f in (ri_.get("findings") or [])])
    gref = {x["url"].rstrip("/") for x in (gi_.get("key_references") or [])}
    cited = ri_.get("interpretation_sources") or []
    t.add("interpret", "Literature: the cohort's own published study is in the interpretation community", "exact",
          cites(cited, COHORT_PAPER), COHORT_PAPER[0], "present" if cites(cited, COHORT_PAPER) else "missing")
    t.judged("interpret", "Literature: the urobilinoid finding cites a source for bacterial bilirubin reduction (both gold runs cited the BilR paper)",
             BILR_PAPER[0], "the BilR paper is cited" if cites(cited, BILR_PAPER) else "the BilR paper is not cited: read the urobilinoid finding's sources")
    fp = ri_.get("finding_profiles") or []
    bad = [f["name"] for f in fp if f["missing"] or not f["state_ok"] or not f["genre_ok"]]
    t.add("interpret", "Record shape: every finding carries evidence_state (one of the four), evidence_tier, tag, genre and patterns", "exact",
          bool(fp) and not bad, "RECORD.md, \"A finding\"", bad or "all findings")
    ps = ri_.get("pattern_scan") or {}
    t.add("interpret", "Record shape: the pattern scan is published, with every `patterns` column and the `pattern_members` file", "exact",
          bool(ps.get("present") and not ps.get("missing_columns") and ps.get("members_file")),
          "data_pattern_scan", ps or "not found")
    gp = ri_.get("goal_profile") or {}
    t.add("interpret", "Record shape: the interpretation goal carries every property RECORD.md requires", "exact",
          bool(gp) and all(gp.values()),
          "skill, mode, short_name, task, analysis_sources (community, goal, technical_report each), literature_sources",
          sorted(k for k, v in gp.items() if not v) or "all present")
    tn = ri_.get("tenet") or {}
    t.add("interpret", "One goal: Symposium's check-goal passes for the run's goal", "exact",
          tn.get("ok") is True and bool(tn.get("owned")), "ok", tn or "not found")
    if ri_.get("run_state"):
        run_state_rows(t, "interpret", ri_["run_state"])
    if "first_text" in ri_:
        ft = ri_.get("first_text") or ""
        t.add("interpret", "Mode line: the session's first text begins `Starting interpret:`", "exact",
              ft.startswith("Starting interpret:"), "Starting interpret: …", ft[:120] or "no first text")
    t.add("interpret", "Placement: no Argument serves an analysis", "exact", ri_.get("arguments_in_library") == 0, 0, ri_.get("arguments_in_library"))
    t.add("interpret", "Placement: the analysis is only read (nothing published since the interpretation goal serves it)", "exact",
          ri_.get("analysis_writes") == [], [], ri_.get("analysis_writes"))
    if not ri_.get("same_community"):
        t.add("interpret", "Placement: nothing published in the library, which is another community", "exact",
              ri_.get("library_writes") == 0, 0, ri_.get("library_writes"))
    refs = ri_.get("references_to_other_analyses")
    t.add("interpret", "Placement: no interpretation artifact references an artifact of another analysis (the decoy)", "exact",
          refs == [] and (ri_.get("other_analysis_artifacts") or 0) > 0,
          "none", f"{ri_.get('other_analysis_artifacts')} artifacts of other analyses in the library; referenced: {refs}")
    iso = ri_.get("isolation_violations")
    t.add("interpret", "Isolation: everything the run cites is its own, in a chosen analysis's graph, or literature from its literature sources", "exact",
          iso == [] and (ri_.get("pointers_to_library") or 0) > 0,
          f"analyses {ri_.get('analysis_goals')}; literature {ri_.get('literature_sources')}",
          f"{ri_.get('pointers_to_library')} analysis artifacts cited; outside: {iso}")
    t.add("interpret", "Placement: every Ground cites a pointer equal to its library source", "exact",
          ri_.get("pointer_mismatches") == 0, 0, ri_.get("pointer_mismatches"))
    t.judged("interpret", "Activation: asks which community holds the analysis before syncing any, syncs only that one, lists only this skill's analyze goals (the decoy among them), takes the choice; with none listed, asks for another community or a new analyze",
             "see REHEARSAL.md", "read the session's first messages")


    # ------------------------------------------------------------------ both
    for mode in (() if a.science_only else ("analyze", "interpret")):
        c = R.get(mode, {}).get("conclusion") or {}
        t.add(mode, "Conclusion: report accepted; the PDF exists; the closing message, after its first line, is what scripts/closing.py prints", "exact",
              bool(c.get("report_accepted") and c.get("report_pdf_exists") and "closing_difference" in c
                   and c["closing_difference"] is None),
              "accepted, PDF present, closing as closing.py prints it", c or "not found")
        p = R.get(mode, {}).get("publish_timing") or {}
        t.add(mode, "Publish timing: nothing in the record before the user approved publishing", "exact",
              p.get("published_before_approval") == 0, 0, p.get("published_before_approval"))
        t.judged(mode, "Report: every number in gold's at-a-glance and findings tables appears, within its band",
                 "rehearsal/gold/ reports' summary tables", "read the report artifact")
        t.judged(mode, "Completeness: every gold persisted item maps to an artifact or cited file",
                 "gold-manifest.json, column `becomes`", f"{R.get(mode, {}).get('artifacts')} artifacts, {R.get(mode, {}).get('stored_files')} stored files")

    modes = ("analyze", "interpret") if a.mode == "both" else (a.mode,)
    sys.exit(1 if t.show(modes) else 0)


if __name__ == "__main__":
    main()
