"""The operational rules ANALYZE.md states, run on the rehearsal's real inputs, against gold.

    make test                          (from the skill's folder; runs this after the other tests)
    python3 rehearsal/criteria.py

A short reference implementation of the rules whose wording decides a compared number: the
sample linkage and the two first-pass filters the user's answers fix (answers A8, A9, A22), the
normalization, zero handling and baseline test they fix (A10, A11, A11b), and the rules the
skill's prose states itself — testability and the removed-feature review in "Sparse and
asymmetric features" and "Post-Analysis Review of Filtered-Out Features", the add-back of answer
A13, and the merge candidates of "Candidate pairs". Each case checks that the stated rule lands
within gold's band in `variation.json`. It checks the wording reproduces gold; whether a session
follows the wording is what a live run checks.

The GNPS2 feature table is a fixture, `fixtures/aligned_features.csv.gz`: the task's
`aligned_features.csv`, gzipped, whose decompressed bytes are checked against its sha256 in
`gold-manifest.json`. Nothing is fetched. Needs numpy, pandas and scipy.
"""

import gzip
import hashlib
import io
import warnings
import json
import pathlib
import sys

import numpy as np
import pandas as pd
from scipy import stats

HERE = pathlib.Path(__file__).resolve().parent
INPUTS = HERE / "inputs"
FIXTURES = HERE / "fixtures"
TABLE = "aligned_features.csv"   # GNPS2 task a9552f8e5018401ba4af91934f916289, nf_output/feature_finding/feature_finding_results/

# answers.md and the prose this checks, one constant per stated value
BLANK_RATIO = 5          # A8: sample mean / solvent-blank mean, at least 5
PREVALENCE = 0.20        # A9: detected in at least 20% of samples in at least one CD surgery group
MIN_TESTABLE = 3         # "Sparse and asymmetric features": fewer detections in the primary comparison is not testable
FLAG_P, FLAG_LFC = 0.05, 0.58   # "Volcano plot by class": the cut-off the review flags on
PPM, RT_MIN = 5.0, 0.1   # A7: merge-candidate windows


def table_bytes():
    """The feature table fixture, checked against gold's digest."""
    want = next(r["sha256"] for r in json.loads((HERE / "gold-manifest.json").read_text())
                if r["path"].endswith("/" + TABLE))
    data = gzip.decompress((FIXTURES / (TABLE + ".gz")).read_bytes())
    got = hashlib.sha256(data).hexdigest()
    if got != want:
        raise SystemExit(f"fixtures/{TABLE}.gz: sha256 {got}, gold's is {want}")
    return data


def samples():
    """A22: the run-order ID less its `PLCL` prefix is Qiita's `anonymized_name`; Qiita is the
    clinical source. Linked samples are those with a disease of cd or uc."""
    runs = pd.read_excel(INPUTS / "CMI_IBD_fecal_metadata_ms_positive.xlsx", dtype=str)
    qiita = pd.read_csv(INPUTS / "11546_20230209-165600_metadata.txt", sep="\t", dtype=str)
    runs["stem"] = runs.ms_filename.str.replace(".mzXML", "", regex=False)
    study = runs[runs.ms_type == "sample"].assign(key=lambda d: d.anonymized_name.str.replace("^PLCL", "", regex=True))
    linked = study.merge(qiita, left_on="key", right_on="anonymized_name", suffixes=("", "_q"))
    linked = linked[linked.disease.isin(["cd", "uc"])].set_index("stem")
    blanks = runs[runs.ms_type == "ctrl_solvent"].stem.tolist()
    return linked, blanks


def load():
    raw = pd.read_csv(io.BytesIO(table_bytes()), low_memory=False).set_index("row ID")
    raw.columns = [c.replace(".mzML Peak area", "") for c in raw.columns]
    return raw


def first_pass(raw, linked, blanks):
    """A8 and A9. Returns the areas of the linked samples and the filter result per feature."""
    areas = raw[linked.index].astype(float)
    blank = raw[blanks].astype(float)
    ratio = areas.mean(axis=1) / blank.mean(axis=1)
    blank_pass = ratio >= BLANK_RATIO
    cd = linked[linked.disease == "cd"]
    prev = pd.concat({g: (areas[cd.index[cd.has_surgery == g]] > 0).mean(axis=1) for g in ("y", "n")}, axis=1)
    prev_pass = (prev >= PREVALENCE).any(axis=1)
    return areas, pd.DataFrame({"blank_pass": blank_pass, "prev_pass": prev_pass, "ratio": ratio})


def baseline(areas, linked, family, unfiltered):
    """A10, A11, A11b: sum (TIC) factors over the family, scaled to the median; zeros to half the
    feature's minimum positive normalized value over the linked samples; log2; Welch t-test on
    the CD first-visit samples, surgery vs none. The unfiltered table takes the family's factors.
    A feature detected in fewer than MIN_TESTABLE CD samples has no result."""
    tic = areas.loc[family].sum(axis=0)
    norm = areas.loc[unfiltered] * (tic.median() / tic)
    half = norm.where(norm > 0).min(axis=1) / 2
    logv = np.log2(norm.where(norm > 0, half, axis=0))
    cd = linked[linked.disease == "cd"]
    first = cd[cd.time_point_month == "0"]
    y, n = first.index[first.has_surgery == "y"], first.index[first.has_surgery == "n"]
    with warnings.catch_warnings():  # constant rows (all imputed) are set to no result below
        warnings.simplefilter("ignore", RuntimeWarning)
        t, p = stats.ttest_ind(logv[y], logv[n], axis=1, equal_var=False)
    out = pd.DataFrame({"lfc": logv[y].mean(axis=1) - logv[n].mean(axis=1), "p": p}, index=logv.index)
    testable = (areas.loc[unfiltered, cd.index] > 0).sum(axis=1) >= MIN_TESTABLE
    out.loc[~testable, ["lfc", "p"]] = np.nan
    out["testable"] = testable
    return out


def bh(p):
    p = np.asarray(p, float)
    order = np.argsort(p)
    ranked = p[order] * len(p) / np.arange(1, len(p) + 1)
    q = np.minimum.accumulate(ranked[::-1])[::-1]
    out = np.empty_like(q)
    out[order] = np.minimum(q, 1)
    return out


def review(filt, res):
    """"Post-Analysis Review of Filtered-Out Features": flag a removed feature whose baseline
    result passes the volcano cut-off; A13 adds back those removed by prevalence alone; a feature
    with no result is never flagged on signal and never added back."""
    removed = ~(filt.blank_pass & filt.prev_pass)
    signal = (res.p < FLAG_P) & (res.lfc.abs() >= FLAG_LFC)
    flagged = removed & signal
    prevalence_only = filt.blank_pass & ~filt.prev_pass
    return flagged, flagged & prevalence_only


def asymmetric_reading(areas, linked, filt):
    """The reading the prose no longer allows, from analyze run 7: flagging a removed feature
    because it is seen in at least 5 samples of one CD surgery group and at most 1 of the other.
    Returns the features A13 would add back under it."""
    cd = linked[linked.disease == "cd"]
    det = {g: (areas[cd.index[cd.has_surgery == g]] > 0).sum(axis=1) for g in ("y", "n")}
    asym = ((det["y"] >= 5) & (det["n"] <= 1)) | ((det["n"] >= 5) & (det["y"] <= 1))
    return asym & filt.blank_pass & ~filt.prev_pass


def detection_statement(raw, areas, linked, final, fres, hits):
    """"Sparse and asymmetric features", how much of the result is detection: the hits with at
    least half their CD values imputed, those of them whose detection differs by Fisher's exact
    test at baseline in the same direction, the Spearman correlation of PC1 (gold's own scores,
    `pca_scores_CD_v3.csv`) with features detected per sample over the whole table, and the
    signed median log2 fold change over the tested family."""
    cd = linked[linked.disease == "cd"]
    imputed = (areas.loc[final, cd.index] == 0).mean(axis=1) >= 0.5
    first = cd[cd.time_point_month == "0"]
    y, n = first.index[first.has_surgery == "y"], first.index[first.has_surgery == "n"]
    sparse = [f for f in hits if imputed[f]]
    agree = 0
    for f in sparse:
        a, c = int((areas.loc[f, y] > 0).sum()), int((areas.loc[f, n] > 0).sum())
        p = stats.fisher_exact([[a, len(y) - a], [c, len(n) - c]])[1]
        agree += p < 0.05 and np.sign(a / len(y) - c / len(n)) == np.sign(fres.lfc[f])
    pc = pd.read_csv(HERE / "gold/handoff_part1_v3/tables/pca_scores_CD_v3.csv").set_index("base")
    detected = (raw[pc.index].astype(float) > 0).sum()
    rho = stats.spearmanr(pc.PC1, detected[pc.index])[0]
    return len(sparse), agree, rho, float(fres.lfc.median())


def baseline_only_imputed(areas, linked, final, hits):
    """The reading "How much of the result is detection" does not take: imputation counted over
    the baseline samples only (analyze run i9's reading)."""
    cd = linked[linked.disease == "cd"]
    first = cd[cd.time_point_month == "0"]
    imputed = (areas.loc[final, first.index] == 0).mean(axis=1) >= 0.5
    return int(imputed[list(hits)].sum())


def strata_correlation(areas, linked, final):
    """"Recommended next steps", a stratified comparison: each surgery type against the same
    no-surgery baseline samples, and the Pearson correlation of the two types' log2 fold changes
    over the testable features."""
    tic = areas.loc[final].sum(axis=0)
    norm = areas.loc[final] * (tic.median() / tic)
    half = norm.where(norm > 0).min(axis=1) / 2
    logv = np.log2(norm.where(norm > 0, half, axis=0))
    cd = linked[linked.disease == "cd"]
    first = cd[cd.time_point_month == "0"]
    none = first.index[first.has_surgery == "n"]

    def lfc(kind):
        s = first.index[(first.has_surgery == "y") & (first.surgery_type == kind)]
        return logv[s].mean(axis=1) - logv[none].mean(axis=1)

    testable = (areas.loc[final, cd.index] > 0).sum(axis=1) >= MIN_TESTABLE
    return stats.pearsonr(lfc("colectomy")[testable], lfc("ileocolonic")[testable])[0]


def candidate_pairs(raw):
    """"Candidate pairs": every pair of M+0 features within both windows of each other, ppm
    taken on the smaller m/z, with no grouping."""
    m0 = raw[raw.isotope == "M+0"]
    mz, rt = m0["row m/z"].astype(float), m0["row retention time"].astype(float)
    srt = mz.sort_values()
    keys, vals = srt.values, srt.index.values
    pairs = set()
    for a in m0.index:
        lo = np.searchsorted(keys, mz[a] * (1 - PPM / 1e6))
        hi = np.searchsorted(keys, mz[a] * (1 + PPM / 1e6), side="right")
        for b in vals[lo:hi]:
            if (b != a and abs(rt[a] - rt[b]) <= RT_MIN
                    and abs(mz[a] - mz[b]) / min(mz[a], mz[b]) * 1e6 <= PPM):
                pairs.add(tuple(sorted((a, b))))
    return pairs


def gold_pairs():
    g = pd.read_csv(HERE / "gold/handoff_part1_v3/tables/feature_merge_candidates_v3.csv")
    return {tuple(sorted(x)) for x in g[["id_a", "id_b"]].values.tolist()}


def gold_hits():
    g = pd.read_csv(HERE / "gold-per-feature.csv").set_index("row_id")
    return set(g.index[g.baseline_q < 0.05])


def run():
    variation = json.loads((HERE / "variation.json").read_text())["tolerance"]
    raw = load()
    linked, blanks = samples()
    areas, filt = first_pass(raw, linked, blanks)
    first_family = filt.index[filt.blank_pass & filt.prev_pass]
    res = baseline(areas, linked, first_family, filt.index)
    flagged, added = review(filt, res)
    final = first_family.union(added[added].index)
    fres = baseline(areas, linked, final, final)
    q = pd.Series(bh(fres.p.fillna(1)), index=fres.index)
    hits = set(q.index[q < 0.05])
    gold = gold_hits()
    jac = len(hits & gold) / len(hits | gold)
    lower = int(((q < 0.05) & (fres.lfc < 0)).sum())
    higher = len(hits) - lower
    n_sparse, n_agree, rho, median_lfc = detection_statement(raw, areas, linked, final, fres, sorted(hits))
    n_baseline_imputed = baseline_only_imputed(areas, linked, final, hits)
    strata_r = strata_correlation(areas, linked, final)
    pairs = candidate_pairs(raw)
    asym_added = int(asymmetric_reading(areas, linked, filt).sum())

    def within(x, ref, pct):
        return abs(x - ref) <= ref * pct / 100

    v = variation
    cases = [
        ("linkage: 324 linked samples, 193 CD", len(linked) == 324 and (linked.disease == "cd").sum() == 193,
         f"{len(linked)} linked, {(linked.disease == 'cd').sum()} CD"),
        ("first pass: retained within 0.1% of 11,242",
         within(len(first_family), v["features_retained_first_pass"]["author"], 0.1), len(first_family)),
        ("review: added back within 40% of 121",
         within(int(added.sum()), v["features_added_back"]["author"], 40), f"{int(added.sum())} of {int(flagged.sum())} flagged"),
        ("review: the detection-pattern reading falls outside the band (the stated rule decides it)",
         not within(asym_added, v["features_added_back"]["author"], 40), f"{asym_added} would be added back"),
        ("final family within 1% of 11,363",
         within(len(final), v["features_retained_final"]["author"], 1), len(final)),
        ("baseline q<0.05 within 5% of 1,540", within(len(hits), v["baseline_q_lt_0.05"]["author"], 5), len(hits)),
        ("lower and higher each within 5% of 1,228 and 312", within(lower, 1228, 5) and within(higher, 312, 5), f"{lower}/{higher}"),
        ("baseline hits Jaccard with gold at least 0.90", jac >= 0.90, round(jac, 3)),
        ("merge candidates: 166 pairs, the same pairs as gold's table", len(pairs) == 166 and pairs == gold_pairs(), len(pairs)),
        ("detection: 727 of 752 mostly-imputed hits also differ in detection", (n_agree, n_sparse) == (727, 752),
         f"{n_agree} of {n_sparse}"),
        ("detection: PC1 against features detected per sample, Spearman -0.82", abs(rho + 0.82) < 0.01, round(rho, 3)),
        ("detection: signed median log2FC over the tested family -0.44", abs(median_lfc + 0.44) < 0.01, round(median_lfc, 3)),
        ("detection: imputation counted over baseline samples only does not give gold's 752 (the stated rule decides it)",
         n_baseline_imputed != n_sparse, f"{n_baseline_imputed} against {n_sparse}"),
        ("surgery types: colectomy and ileocolonic effects correlate at Pearson 0.62", abs(strata_r - 0.62) < 0.01,
         round(strata_r, 3)),
    ]
    return cases


def main():
    bad = 0
    cases = run()
    for label, ok, got in cases:
        bad += not ok
        print(f"  [{'ok ' if ok else 'FAIL'}] {label}: {got}")
    print(f"\n  criteria: {len(cases) - bad}/{len(cases)}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
