"""Tests of scripts/check_stages.py: it passes a run whose artifacts hold every always-imported
input and every stage RECORD.md names, and every block of ANALYZE.md's "What Each Stage Records",
and names each input, stage, table, file, section citation, block and key that is missing.

    python3 -I tests/test_check_stages.py

Each case writes a run folder whose artifacts/ is built from RECORD.md's own stage table, then
takes something out. Standard library only; exits 0 when every case passes.
"""

import contextlib
import io
import json
import pathlib
import sys
import tempfile

SKILL = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SKILL / "scripts"))
import check_stages  # noqa: E402

RECORD_MD = (SKILL / "reference" / "RECORD.md").read_text(encoding="utf-8")
STAGES = check_stages.stage_table(RECORD_MD)
IMPORTS = check_stages.always_imports(RECORD_MD)
BLOCKS = check_stages.stage_blocks((SKILL / "reference" / "ANALYZE.md").read_text(encoding="utf-8"))
PREFIX = "qa_member_analyst_study"


def artifacts():
    """A whole analysis: each always-imported input, and per stage its Analysis citing a real
    section, and its Data."""
    out = {f"input_{k}": {"artifact": {"name": f"qa_member_importer_study_input_{k}_v1", "type": "Data"}}
           for k in IMPORTS}
    for stage, (tables, files) in STAGES.items():
        out[f"analysis_{stage}"] = {"artifact": {
            "name": f"{PREFIX}_analysis_{stage}_v1", "type": "Analysis",
            "procedure": f'{stage}: per ANALYZE.md, "13B. Detection-Rate Bins and MS/MS Match Rate"; parameters ...'}}
        art = {"name": f"{PREFIX}_data_{stage}_v1", "type": "Data"}
        art.update({t: "col\n1\n" for t in tables})
        objects = [{"name": f"{t}_csv", "type": "Content"} for t in tables]
        objects += [{"name": f"{f}_download", "type": "Content"} for f in files]
        out[f"data_{stage}"] = {"artifact": art, "objects": objects}
    first = out[f"analysis_{next(iter(STAGES))}"]["artifact"]
    first["procedure"] += "\n\n" + record_text()
    return out


def record_text(blocks=None):
    """Every block of "What Each Stage Records", as a procedure states it, each field given."""
    return "\n\n".join(f"{b}:\n" + "\n".join(f"  {k}: stated" for k in keys)
                       for b, keys in (blocks or BLOCKS).items())


RUN_JSON = {"mode": "analyze", "task": {"id": "a95", "host": "gnps2.org"},
            "question": "Does surgery change stool chemistry?", "reuse": "none"}


#: the run's publishing state: the goal short name every artifact's name holds
PUBLISHING = {"goal_short_name_default": "study"}


def run_check(arts, run_json=RUN_JSON, publishing=PUBLISHING):
    with tempfile.TemporaryDirectory() as tmp:
        run = pathlib.Path(tmp)
        (run / "artifacts").mkdir()
        if publishing is not None:
            (run / "publishing.json").write_text(json.dumps(publishing))
        if run_json is not None:
            (run / "run.json").write_text(json.dumps(run_json))
        for a in arts.values():
            (run / "artifacts" / f"{a['artifact']['name']}.json").write_text(json.dumps(a))
        args = [str(run)]
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = check_stages.main(args)
        return code, out.getvalue()


def case_a_whole_analysis_is_complete():
    code, out = run_check(artifacts())
    return code == 0 and out.strip() == "complete", out


def case_a_missing_stage_is_named():
    arts = artifacts()
    del arts["analysis_multivariate"], arts["data_multivariate"]
    code, out = run_check(arts)
    ok = code == 1 and "analysis_multivariate: the stage's Analysis" in out and "data_multivariate: the stage's output" in out
    return ok, out


def case_a_table_moved_to_a_file_counts_as_present():
    arts = artifacts()
    d = arts["data_detection_rate"]
    del d["artifact"]["bins"]
    d["objects"] = [o for o in d["objects"] if o["name"] != "bins_csv"]
    d["objects"].append({"name": "bins_download", "type": "Content"})
    code, out = run_check(arts)
    return code == 0 and out.strip() == "complete", out


def case_a_missing_table_and_file_are_named():
    arts = artifacts()
    d = arts["data_detection_rate"]
    del d["artifact"]["bins"]
    d["objects"] = [o for o in d["objects"] if o["name"] != "per_feature_download"]
    code, out = run_check(arts)
    ok = code == 1 and "data_detection_rate.bins: the table, as a property" in out and "data_detection_rate.per_feature_download" in out
    return ok, out


def case_a_procedure_must_cite_a_real_section():
    arts = artifacts()
    arts["analysis_statistics"]["artifact"]["procedure"] = "Welch tests, BH q-values"
    arts["analysis_sensitivity"]["artifact"]["procedure"] = 'per ANALYZE.md, "Sensitivity analyses"'
    code, out = run_check(arts)
    ok = (code == 1 and "analysis_statistics: its procedure names no section" in out
          and 'analysis_sensitivity: its procedure names a section ANALYZE.md does not have: "Sensitivity analyses"' in out)
    return ok, out


def case_a_missing_import_is_named():
    arts = artifacts()
    del arts["input_msms_spectra"]
    code, out = run_check(arts)
    return code == 1 and "input_msms_spectra: the import of an input every analysis imports" in out, out


def case_the_blocks_are_read_from_analyze_md():
    ok = (BLOCKS["normalization"][:2] == ["inputstate", "method"] and "batchcorrection" in BLOCKS
          and "provenance" in BLOCKS and "dataset" in BLOCKS)
    return ok, list(BLOCKS)


def case_a_missing_block_is_named():
    arts = artifacts()
    first = arts[f"analysis_{next(iter(STAGES))}"]["artifact"]
    first["procedure"] = first["procedure"].replace("normalization:\n", "normalization_notes\n")
    code, out = run_check(arts)
    return code == 1 and "normalization: no Analysis's procedure holds this block" in out, out


def case_a_missing_key_is_named():
    arts = artifacts()
    first = arts[f"analysis_{next(iter(STAGES))}"]["artifact"]
    first["procedure"] = first["procedure"].replace("  method: stated\n  normalizationfactor", "  normalizationfactor")
    code, out = run_check(arts)
    return code == 1 and "normalization: the block lacks method" in out, out


def case_a_block_in_a_fence_or_another_spelling_is_read():
    arts = artifacts()
    blocks = {b: k for b, k in BLOCKS.items() if b != "normalization"}
    first = arts[f"analysis_{next(iter(STAGES))}"]["artifact"]
    first["procedure"] = ('per ANALYZE.md, "13B. Detection-Rate Bins and MS/MS Match Rate".\n\n'
                          + record_text(blocks)
                          + "\n\nThe normalisation, as decided:\n```yaml\nNormalisation:\n"
                          "    Input State: raw\n    Method: sum (TIC)   # the user's choice\n"
                          "    Normalisation Factor: total signal\n    data_state: normalized\n"
                          "    methods_compared:\n      - sum\n      - rCLR\n```")
    code, out = run_check(arts)
    return code == 0 and out.strip() == "complete", out


def case_blocks_are_gathered_across_the_analyses():
    arts = artifacts()
    stages = list(STAGES)
    first = arts[f"analysis_{stages[0]}"]["artifact"]
    first["procedure"] = 'per ANALYZE.md, "13B. Detection-Rate Bins and MS/MS Match Rate".\n\n' + record_text(
        {b: k for b, k in BLOCKS.items() if b != "normalization"})
    arts[f"analysis_{stages[3]}"]["artifact"]["procedure"] += "\n" + record_text({"normalization": BLOCKS["normalization"]})
    code, out = run_check(arts)
    return code == 0 and out.strip() == "complete", out


def case_the_always_imported_inputs_are_read_from_record_md():
    return IMPORTS == ["feature_table", "msms_spectra", "task_parameters"], IMPORTS


def case_the_stage_table_is_read_from_record_md():
    ok = ("multivariate" in STAGES and STAGES["detection_rate"] == (["bins", "cumulative"], ["per_feature"])
          and not any(s.startswith("followup") for s in STAGES))
    return ok, STAGES


CASES = [
    ("a whole analysis is complete", case_a_whole_analysis_is_complete),
    ("a missing stage is named", case_a_missing_stage_is_named),
    ("a missing table and a missing file are named", case_a_missing_table_and_file_are_named),
    ("each procedure cites a section ANALYZE.md has", case_a_procedure_must_cite_a_real_section),
    ("a missing always-imported input is named", case_a_missing_import_is_named),
    ("the always-imported inputs are read from RECORD.md", case_the_always_imported_inputs_are_read_from_record_md),
    ("the stage table is read from RECORD.md, follow-ups left out", case_the_stage_table_is_read_from_record_md),
    ("the decision-record blocks are read from ANALYZE.md", case_the_blocks_are_read_from_analyze_md),
    ("a missing decision-record block is named", case_a_missing_block_is_named),
    ("a missing key of a block is named", case_a_missing_key_is_named),
    ("a block in a code fence, or in another case or spelling, is read", case_a_block_in_a_fence_or_another_spelling_is_read),
    ("the blocks are gathered across the run's Analyses", case_blocks_are_gathered_across_the_analyses),
]


def case_each_reuse_answer_passes_in_canonical_form():
    outs = [run_check(artifacts(), run_json={**RUN_JSON, "reuse": r})
            for r in ("none", " None ", "GOALS")]
    return all(c == 0 for c, _ in outs), outs


def case_a_reuse_that_is_not_none_or_goals_is_named():
    outs = []
    for bad in ({"choice": "none", "note": "declined"}, "no", "communities", False, None):
        rj = {**RUN_JSON, "reuse": bad} if bad is not None else {k: v for k, v in RUN_JSON.items() if k != "reuse"}
        outs.append(run_check(artifacts(), run_json=rj))
    return all(c == 1 and out.strip().startswith("run.json reuse:") and out.count("\n") == 1
               for c, out in outs), outs


def case_the_other_run_json_fields_are_named():
    cases = {
        "run.json mode:": {**RUN_JSON, "mode": "interpret"},
        "run.json task:": {**RUN_JSON, "task": "a95"},
        "run.json question:": {k: v for k, v in RUN_JSON.items() if k != "question"},
    }
    outs = {k: run_check(artifacts(), run_json=v) for k, v in cases.items()}
    no_task_host = run_check(artifacts(), run_json={**RUN_JSON, "task": {"id": "a95"}})
    ok = all(c == 1 and out.strip().startswith(k) for k, (c, out) in outs.items())
    return ok and no_task_host[0] == 1 and "run.json task:" in no_task_host[1], (outs, no_task_host)


def case_a_missing_run_json_is_named():
    code, out = run_check(artifacts(), run_json=None)
    return code == 1 and out.startswith("run.json: not readable JSON"), out


def case_the_group_by_batch_table_is_required_where_batch_exists():
    arts = artifacts()
    d = arts["data_batch"]
    del d["artifact"]["group_by_batch"]
    d["objects"] = [o for o in d["objects"] if o["name"] != "group_by_batch_csv"]
    code, out = run_check(arts)
    ok = code == 1 and "data_batch.group_by_batch: the table, as a property" in out
    return ok and check_stages.conditional_tables(RECORD_MD) == {"batch": {"group_by_batch"}}, out


def case_the_group_by_batch_table_is_not_required_without_batch():
    arts = artifacts()
    d = arts["data_batch"]
    del d["artifact"]["group_by_batch"]
    d["objects"] = [o for o in d["objects"] if o["name"] != "group_by_batch_csv"]
    d["artifact"]["check_summary"] = ("item,value\nstatus,batch correction not possible: no injection order or "
                                      "batch information\n")
    code, out = run_check(arts)
    return code == 0 and out.strip() == "complete", out


def case_a_pointer_to_a_stage_table_is_not_the_stage():
    """A pointer, `pointer_data_<stage>`, published after the stage's own `data_<stage>`, is not
    taken for it: the stage's tables are read from its own output."""
    arts = artifacts()
    stage = next(iter(STAGES))
    arts["pointer"] = {"artifact": {"name": f"qa_member_importer_study_pointer_data_{stage}_v2", "type": "Data",
                                    "rows": "col\n1\n"},
                       "objects": [{"name": "rows_csv", "type": "Content"}]}
    code, out = run_check(arts)
    return code == 0 and out.strip() == "complete", out


def case_link_back_copies_of_reused_stages_are_checked_as_any_other():
    """A reused import and stage are the run's link-back copies, under their own topics, each with
    a link-back `download`, the import's with an `import_method`: the analysis is complete.
    Without a copy, the stage is missing, as any other."""
    back = {"name": "download", "type": "Content", "groundable": False,
            "location": "http://127.0.0.1:8790/v1/communities/lib/artifacts/qa_member_analyst_earlier_data_merges_v1"}
    arts = artifacts()
    arts["input_msms_spectra"]["artifact"]["import_method"] = "copied from lib, the earlier analysis's artifact of this topic"
    for key in ("input_msms_spectra", "analysis_merges", "data_merges"):
        arts[key].setdefault("objects", []).append(dict(back))
    whole = run_check(arts)
    del arts["analysis_merges"], arts["data_merges"]
    code, out = run_check(arts)
    return (whole == (0, "complete\n") and code == 1 and "analysis_merges: the stage's Analysis" in out
            and "data_merges: the stage's output" in out), (whole, out)


LINK_BACK = {"name": "download", "type": "Content", "groundable": False,
             "location": "http://127.0.0.1:8790/v1/communities/lib/artifacts/qa_member_analyst_earlier_analysis_qc_v1"}


def copied_first_stage(arts):
    """The first stage's Analysis made a link-back copy of an earlier run's, holding that run's
    blocks; returns the next stage's Analysis, which the run carries out itself."""
    stages = iter(STAGES)
    first = arts[f"analysis_{next(stages)}"]
    first.setdefault("objects", []).append(dict(LINK_BACK))
    return arts[f"analysis_{next(stages)}"]["artifact"]


def case_the_design_held_only_by_a_copy_is_named():
    """A reusing run whose only `dataset` and `experimental_design` are in a link-back copy has not
    stated its own: both are named, and nothing else."""
    arts = artifacts()
    copied_first_stage(arts)
    code, out = run_check(arts)
    lines = out.strip().splitlines()
    return (code == 1 and len(lines) == 2 and all("only a link-back copy holds this block" in ln for ln in lines)
            and {ln.split(":")[0] for ln in lines} == set(check_stages.RUN_OWN)), out


def case_the_runs_own_design_beside_a_copy_passes():
    """The run states `dataset` and `experimental_design` in the first Analysis it carries out
    itself, beside a copy holding the earlier run's: complete."""
    arts = artifacts()
    own = copied_first_stage(arts)
    own["procedure"] += "\n\n" + record_text({b: BLOCKS[b] for b in check_stages.RUN_OWN})
    return run_check(arts) == (0, "complete\n"), run_check(arts)


def case_a_missing_goal_short_name_is_named():
    code, out = run_check(artifacts(), publishing={})
    return code == 1 and "publishing.json: no goal_short_name_default" in out, out


def case_another_goals_artifacts_are_not_the_runs():
    """An artifact of another goal (short name `survey`) is not taken for the run's own."""
    arts = artifacts()
    stage = next(iter(STAGES))
    data = arts.pop(f"data_{stage}")
    data["artifact"]["name"] = f"qa_member_analyst_survey_data_{stage}_v1"
    arts["other"] = data
    code, out = run_check(arts)
    return code == 1 and f"data_{stage}: the stage's output" in out, out


CASES += [
    ("a pointer to a stage's table is not taken for the stage's output", case_a_pointer_to_a_stage_table_is_not_the_stage),
    ("link-back copies of reused stages are checked as any other", case_link_back_copies_of_reused_stages_are_checked_as_any_other),
    ("the design held only by a link-back copy is named", case_the_design_held_only_by_a_copy_is_named),
    ("the run's own design beside a copy's passes", case_the_runs_own_design_beside_a_copy_passes),
    ("a missing goal short name is named", case_a_missing_goal_short_name_is_named),
    ("another goal's artifact is not taken for the run's", case_another_goals_artifacts_are_not_the_runs),
    ("the group-by-batch table is required where run order and batch exist",
     case_the_group_by_batch_table_is_required_where_batch_exists),
    ("the group-by-batch table is not required without run order or batch",
     case_the_group_by_batch_table_is_not_required_without_batch),
]


CASES += [
    ("each reuse answer passes, trimmed and case aside", case_each_reuse_answer_passes_in_canonical_form),
    ("a reuse that is not none or goals is named", case_a_reuse_that_is_not_none_or_goals_is_named),
    ("a wrong mode, task or question in run.json is named", case_the_other_run_json_fields_are_named),
    ("a missing run.json is named", case_a_missing_run_json_is_named),
]


def main():
    ok = 0
    for label, fn in CASES:
        good, detail = fn()
        ok += good
        print(f"  [{'ok ' if good else 'FAIL'}] {label}")
        if not good:
            print(f"         {detail}")
    print(f"\n  check_stages.py: {ok}/{len(CASES)}")
    return 0 if ok == len(CASES) else 1


if __name__ == "__main__":
    sys.exit(main())
