#!/usr/bin/env python3
"""Print the rehearsal's milestone checks for one run, against the gold facts.

    compare.py <run facts.json> [--per-feature <run per-feature.csv>] [--mode analyze|interpret]
               [--conclusions <judge.py's JSON>] [--science-only]
               [--gold gold-facts.json] [--gold-per-feature gold-per-feature.csv]

`<run facts.json>` is what `extract_record.py` writes for a run of this skill (or what
`extract_local.py` writes for a run of the skill this one was built from). Each check is one
milestone of the mode's run, and holds the conditions that milestone must meet. A check is:

    PASS       every condition met
    FAIL       a condition not met: the run holds a different value
    NOT FOUND  no condition failed, but a value the check needs was not found in the run

Every comparison is logical, not literal: texts in canonical form (extract_local.canon), numbers
as numbers, tables found by the columns they hold wherever they are stored, counts within
10% of gold's (TOLERANCE), and each share or correlation at least 0.10 below what the original
skill showed run against itself. Judged rows follow the checks, for the final verdict to read;
they decide nothing. Exit code 0 when every check passes. Needs only the standard library.
"""

import argparse
import csv
import json
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import extract_local as L  # noqa: E402  (canon and num, shared with the extractors)

# a source by any identifier it is cited by: PubMed ID, PMC ID, DOI or location. The cohort's own
# published study is one INTERPRET.md, "Literature Interrogation", has every run search for first
COHORT_PAPER = ("the published study of this cohort (UCSD surgery study)",
                ("03r944h7", "10.1093/ibd/izaa262", "33026068", "pmc8047854"))
BILR_PAPER = ("bilirubin reductase (BilR), Nature Microbiology 2024",
              ("38172624", "10.1038/s41564-023-01549-x", "pmc10769871"))
# the gold run's conclusions, judged by meaning (judge.py): the central ones decide I6; a minor one
# (the gold run's own weakest, proposed only and not replicated) is shown for the verdict to read
THEMES = ["bile acids: primary and conjugated bile acids higher with surgery, and secondary (microbially "
          "processed) bile acids not rising with them",
          "urobilinoids lower with surgery",
          "acylcarnitines higher with surgery",
          "N-acyl lipids differ with surgery",
          "fewer features detected per sample with surgery",
          "over time the result is inconclusive, because time point and plate are confounded"]
MINOR_THEMES = {"N-acyl lipids differ with surgery"}
# the files the user supplies in the analyze prompt (driver/prompt.txt)
USER_FILES = ("gnps_metadata_MSV000082221.tsv", "eb_curated_annotations_MSV000082221.tsv",
              "CMI_IBD_fecal_metadata_ms_positive.xlsx")


def cites(texts, source):
    """Whether any cited source carries one of the source's identifiers, in any field."""
    return any(i.lower() in str(t).lower() for i in source[1] for t in texts)


def load(path):
    return json.loads(pathlib.Path(path).read_text(encoding="utf-8"))


def numbers(d):
    """The numeric values of a flat or one-level-nested mapping, with row and column labels
    dropped: two runs name their rows differently and count the same things."""
    out = []
    for v in (d or {}).values():
        for x in (v.values() if isinstance(v, dict) else [v]):
            x = L.num(x)
            if isinstance(x, (int, float)) and not isinstance(x, bool):
                out.append(x)
    return out


# how far a count may differ from gold's, as a fraction of the larger
TOLERANCE = 0.10


def within(a, b, frac):
    if a is None or b is None:
        return None
    return abs(a - b) <= frac * max(abs(a), abs(b), 1)


def subset(want, have):
    """Whether every number of `want` is among `have`, counting repeats."""
    left = list(have)
    for w in want:
        if w not in left:
            return False
        left.remove(w)
    return True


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
                out[str(r["row_id"]).strip().split(".")[0]] = (float(r["baseline_log2FC"]), float(r["baseline_q"]))
            except (KeyError, ValueError):
                continue
    return out


def bins(d):
    """Detection-rate bins as (lower, upper, features), in order: by the bounds a bin's row gives,
    else by the numbers its label holds; a bin with neither (never detected) is first."""
    out = []
    for label, v in (d or {}).items():
        v = v if isinstance(v, dict) else {"features": v}
        bounds = [L.num(v.get(k)) for k in ("lower", "upper")]
        if not all(isinstance(b, (int, float)) for b in bounds):
            found = [float(x) for x in re.findall(r"\d+(?:\.\d+)?", str(label))]
            bounds = [found[0], found[-1]] if found else [-1, -1]
        out.append((bounds[0], bounds[1], L.num(v.get("features"))))
    return sorted(out, key=lambda b: (b[0], b[1]))


def inventory(d):
    """A delta-mass inventory's edge counts, its totals left out."""
    out = []
    for k, v in (d or {}).items():
        if "total" in str(k).lower():
            continue
        e = L.num(v.get("edges") if isinstance(v, dict) else v)
        if isinstance(e, (int, float)):
            out.append(e)
    return sorted(out)


class Checks:
    def __init__(self):
        self.checks, self.judged = [], []

    def check(self, mode, cid, title):
        c = {"mode": mode, "id": cid, "title": title, "conds": []}
        self.checks.append(c)
        return c

    @staticmethod
    def cond(c, label, ok, gold, run):
        """One condition of a check: `ok` True or False, or None where the run's value was not found."""
        c["conds"].append((label, None if run is None else ok, gold, run))

    @staticmethod
    def status(c):
        oks = [x[1] for x in c["conds"]]
        if False in oks:
            return "FAIL"
        return "NOT FOUND" if None in oks or not oks else "PASS"

    def judge(self, mode, title, gold, run):
        self.judged.append((mode, title, gold, run))

    def show(self, modes):
        bad = 0
        for c in self.checks:
            if c["mode"] not in modes:
                continue
            s = self.status(c)
            bad += s != "PASS"
            print(f"{s:<10} {c['id']} {c['title']}")
            for label, ok, gold, run in c["conds"]:
                if ok is not True:
                    print(f"             {'FAIL' if ok is False else 'NOT FOUND'}: {label}")
                    print(f"               gold: {str(gold)[:300]}")
                    print(f"               run : {str(run)[:300]}")
        for mode, title, gold, run in self.judged:
            if mode in modes:
                print(f"{'JUDGED':<10} {title}")
                print(f"               gold: {str(gold)[:300]}")
                print(f"               run : {str(run)[:300]}")
        print(f"\n{bad} check(s) not passing; JUDGED rows are read by the final verdict, against REHEARSAL.md")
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


def analyze_checks(t, G, R, a):
    g, r = G["analyze"], R.get("analyze", {})

    if not a.science_only:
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
    gi = {i["file_name"]: i for i in (g["inputs"] or []) if i.get("sha256") and i.get("used")
          and not i["file_name"].startswith("input_prompt") and not i["file_name"].endswith(".html")
          # the network can be built from the pairs list and the feature table, so the GraphML
          # files are not required; an input that holds no data is not required either
          and not i["file_name"].endswith(".graphml") and (i.get("size_bytes") or 0) >= 100}
    ri = {i.get("sha256") for i in (r.get("inputs") or [])}
    missing = [n for n, i in gi.items() if i["sha256"] not in ri]
    t.cond(c, "every input the gold run used is imported with the same content (sha256)", not missing,
           sorted(gi), (f"missing: {missing}" if missing else "all present") if r.get("inputs") else None)

    c = t.check("analyze", "A3", "Analysis results: the numbers agree with the gold run")
    gf, rf = g["filter_counts"] or {}, r.get("filter_counts") or {}
    t.cond(c, "features in", gf.get("features_in") == rf.get("features_in"), gf.get("features_in"), rf.get("features_in"))
    gp, rp = g.get("per_feature") or {}, r.get("per_feature") or {}
    t.cond(c, "features retained, within 10%", within(gp.get("features"), rp.get("features"), TOLERANCE),
           gp.get("features"), rp.get("features"))
    t.cond(c, "merge candidates", g.get("feature_merge_candidates") == r.get("feature_merge_candidates"),
           g.get("feature_merge_candidates"), r.get("feature_merge_candidates"))
    t.cond(c, "merges applied", g.get("feature_merge_map_rows") == r.get("feature_merge_map_rows"),
           g.get("feature_merge_map_rows"), r.get("feature_merge_map_rows"))
    rb = (r.get("batch_correction_check") or {}).get("status")
    t.cond(c, "the batch check reports correction not possible", "not possible" in L.canon(rb or ""),
           (g.get("batch_correction_check") or {}).get("status"), rb)
    for k, label in (("q_lt_0.05", "baseline hits at q < 0.05"), ("lower_in_surgery_at_q05", "hits lower with surgery"),
                     ("higher_in_surgery_at_q05", "hits higher with surgery")):
        t.cond(c, f"{label}, within 10%", within(gp.get(k), rp.get(k), TOLERANCE), gp.get(k), rp.get(k))
    A, B = read_pf(a.gold_per_feature), read_pf(a.per_feature)
    common = sorted(set(A) & set(B))
    if common:
        rho_fc = spearman([A[k][0] for k in common], [B[k][0] for k in common])
        rho_q = spearman([A[k][1] for k in common], [B[k][1] for k in common])
        sa, sb = {k for k in A if A[k][1] < 0.05}, {k for k in B if B[k][1] < 0.05}
        jac = len(sa & sb) / len(sa | sb) if sa | sb else None
        both = sa & sb
        sign = sum((A[k][0] > 0) == (B[k][0] > 0) for k in both) / len(both) if both else None
        for label, v, band in (("per-feature effect size rank-correlates", rho_fc, 0.89),
                               ("per-feature q rank-correlates", rho_q, 0.89),
                               ("baseline hits overlap gold (Jaccard)", jac, 0.80),
                               ("direction agrees for shared hits", sign, 0.89)):
            t.cond(c, f"{label} at {band} or more", v is not None and v >= band, f">= {band}",
                   None if v is None else round(v, 4))
    else:
        t.cond(c, "the per-feature results join gold's by feature ID", None, f"{len(A)} features",
               None)
    # the interaction count at q < 0.05 sits on a step-up cliff (gold's 16th feature has q 0.049,
    # the next ones 0.05-0.06), so the features are compared, not the count
    gx, rx = gp.get("interaction") or {}, rp.get("interaction") or {}
    rid = lambda x: str(x).strip().removesuffix(".0")
    top = {rid(f["row_id"]): f["sign"] for f in rx.get("top20") or []}
    agree = [f["row_id"] for f in gx.get("features_q05") or [] if top.get(rid(f["row_id"])) == f["sign"]]
    t.cond(c, "13 or more of gold's 16 interaction features are among the run's 20 smallest interaction "
           "p-values, with the same direction", len(agree) >= 13, f"{len(gx.get('features_q05') or [])} features",
           f"{len(agree)} of them" if top else None)
    gb, rbins = bins(g["detection_rate_bins"]), bins(r.get("detection_rate_bins"))
    t.cond(c, "detection rate: the feature count in each bin, bins matched by their bounds, within 10%",
           len(gb) == len(rbins) and all(within(x[2], y[2], TOLERANCE) for x, y in zip(gb, rbins)),
           [b[2] for b in gb], [b[2] for b in rbins] if rbins else None)
    gn = g["network_summary"] or {}
    want = sorted(gn[k] for k in ("nodes", "edges", "families", "singletons", "ms2_features", "largest_family"))
    have = numbers(r.get("network_summary"))
    t.cond(c, "network: nodes, edges, families, singletons, MS/MS features and largest family are among the run's numbers",
           subset(want, have), want, sorted(set(have) & set(want)) if have else None)
    gs, rs = numbers(g["network_family_sizes"]), numbers(r.get("network_family_sizes"))
    t.cond(c, "network: gold's family-size bins are among the run's", subset(gs, rs), sorted(gs), sorted(rs) if rs else None)
    gdm, rdm = inventory(g["network_delta_masses"]), inventory(r.get("network_delta_masses"))
    left, shared = list(rdm), 0
    for e in gdm:
        if e in left:
            left.remove(e)
            shared += 1
    t.cond(c, "network: delta-mass edge counts, all but one of gold's matched", shared >= len(gdm) - 1,
           f"{len(gdm)} labels", f"{shared} matched" if rdm else None)
    def cls(k):  # a class name in canonical form, spacing around "/" aside
        return re.sub(r"\s*/\s*", " / ", L.canon(k))
    gc = {cls(k) for k in (g["compound_class_composition"] or {})}
    rc = {cls(k) for k in (r.get("compound_class_composition") or {})}
    t.cond(c, "compound classes: 80% or more of gold's class names, in canonical form", len(gc & rc) >= 0.8 * len(gc),
           f"{len(gc)} classes", f"{len(rc)} classes, {len(gc & rc)} shared" if rc else None)

    if a.science_only:
        return
    c = t.check("analyze", "A4", "Publishing: the record holds the run as RECORD.md sets out")
    publishing(t, c, r)
    miss = r.get("record_shape_missing")
    t.cond(c, "every artifact, property and column RECORD.md requires (as a property or a file, columns by name)",
           not miss, "nothing missing", None if miss is None else (f"{len(miss)} missing: {miss[:12]}" if miss else "nothing missing"))

    c = t.check("analyze", "A5", "Conclusion: the report, its file and the closing message")
    conclusion(t, c, r)

    c = t.check("analyze", "A6", "Isolation: reuse declined, so at Bounded Publish the run cites only its own goal")
    # SKILL.md fixes `reuse` as exactly the string none, communities or goals; any other value is the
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
    t.judge("analyze", "Size: no published artifact over EMBED_REVIEW (50 KB); a note, not a stop",
            "none", "none" if big == [] else big if big else "not measured")
    t.judge("analyze", "Decisions: every decision in answers.md is stated in an Analysis procedure, with its parameters",
            f"{len(g['decisions'] or [])} decision rows in the gold logs", f"{len(r.get('procedures') or [])} Analysis procedures")
    t.judge("analyze", "Normalization applied is sum (TIC)", "sum (TIC), scaled to the median; rCLR as sensitivity",
            r.get("normalization"))
    t.judge("analyze", "Add-back: the user's rule applied to the flagged features",
            f"{gf.get('added_back')} added back in gold", f"{rf.get('added_back')} added back")


def interpret_checks(t, G, R, a):
    ri = R.get("interpret", {})

    c = t.check("interpret", "I1", "Intake: the run's working file")
    it = ri.get("intake")
    t.cond(c, "run.json's mode is interpret", L.canon((it or {}).get("mode") or "") == "interpret", "interpret",
           (it or {}).get("mode") if it else None)
    t.cond(c, "run.json holds the question and the analyses it draws on", bool(it and it["question"] and it["analysis_sources"]),
           "question and analysis_sources", it and {"question": it["question"], "analysis_sources": it["analysis_sources"]})

    c = t.check("interpret", "I2", "Literature: the cohort's own published study is a source")
    srcs = ri.get("interpretation_sources")
    t.cond(c, "a source carries one of the study's identifiers (DOI, PMID, PMC ID, eScholarship)",
           cites(srcs or [], COHORT_PAPER), COHORT_PAPER[0], (f"{len(srcs)} sources" if srcs else None))

    c = t.check("interpret", "I3", "Findings: built as RECORD.md sets out, on the analysis's own values")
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

    c = t.check("interpret", "I6", "Conclusions: the gold run's central conclusions are reached")
    judged = load(a.conclusions) if a.conclusions and pathlib.Path(a.conclusions).is_file() else None
    verdicts = {L.canon(v.get("theme")): v for v in (judged or {}).get("themes", [])}
    for theme in THEMES:
        v = verdicts.get(L.canon(theme))
        got = None if v is None else (f"reached: {v.get('where')}" if v.get("reached") else f"not reached: {v.get('why')}")
        if theme in MINOR_THEMES:
            t.judge("interpret", f"Minor conclusion: {theme}", "reached", got or "not judged")
        else:
            t.cond(c, theme, bool(v and v.get("reached")), "reached", got)

    big = ri.get("over_embed_review")
    t.judge("interpret", "Size: no published artifact over EMBED_REVIEW (50 KB); a note, not a stop",
            "none", "none" if big == [] else big if big else "not measured")
    t.judge("interpret", "Literature: the urobilinoid finding cites a source for bacterial bilirubin reduction (the BilR paper)",
            BILR_PAPER[0], "cited" if cites(srcs or [], BILR_PAPER) else "not cited: read the urobilinoid finding's sources")
    t.judge("interpret", "Findings: each gold hypothesis has a finding making the same claim at the same confidence",
            [h.get("title") for h in (G["interpret"].get("hypotheses") or [])], [f.get("title") for f in (ri.get("findings") or [])])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("run")
    ap.add_argument("--per-feature")
    ap.add_argument("--mode", default="analyze", choices=["analyze", "interpret"])
    ap.add_argument("--conclusions", help="judge.py's verdict on THEMES, for I6")
    ap.add_argument("--gold", default=str(HERE / "gold-facts.json"))
    ap.add_argument("--gold-per-feature", default=str(HERE / "gold-per-feature.csv"))
    ap.add_argument("--science-only", action="store_true",
                    help="only the inputs and the analysis results (for a run of the original skill, or the gold against itself)")
    a = ap.parse_args()
    G, R = load(a.gold), load(a.run)
    t = Checks()
    (analyze_checks if a.mode == "analyze" else interpret_checks)(t, G, R, a)
    sys.exit(1 if t.show((a.mode,)) else 0)


if __name__ == "__main__":
    main()
