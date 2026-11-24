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
from extract_record import CALL_SITES, run_state  # noqa: E402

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
    return all(got.values()) and len(got) == 3, got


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


CASES = [
    ("a complete run folder passes every run-state row", case_a_complete_run_folder_passes),
    ("each fault fails its row", case_each_fault_fails_its_row),
    ("no run folder gives no run state", case_no_run_folder_gives_no_run_state),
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
