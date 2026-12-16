"""Tests of scripts/names.py: an artifact is the goal it serves and its topic, the whole of its name
after the first `_<goal short name>_` and before `_v<N>` (reference/RECORD.md, "Names"), under that
goal's short name; so a topic is never taken for another whose name contains it, and one goal's
artifact never for another's.

    python3 -I tests/test_names.py

Standard library only; exits 0 when every case passes.
"""

import json
import pathlib
import sys
import tempfile

SKILL = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SKILL / "scripts"))
import names  # noqa: E402

SHORT = "ibd_interpret_r1"


def name(topic, account="qa_member", role="researcher", short=SHORT, v=1):
    return f"{account}_{role}_{short}_{topic}_v{v}"


def case_a_pointer_is_not_the_table_it_copies():
    got = (names.topic(name("data_pattern_scan"), SHORT), names.topic(name("pointer_data_pattern_scan", role="importer"), SHORT))
    return got == ("data_pattern_scan", "pointer_data_pattern_scan"), got


def case_the_report_topics_are_distinct():
    topics = ("report", "main_report", "technical_report", "source_smith_2021_case_report")
    got = tuple(names.topic(name(t, role="scout"), SHORT) for t in topics)
    return got == topics, got


def case_an_account_with_underscores_is_read():
    got = names.topic(name("finding_bile_acids", account="qa_lab_member"), SHORT)
    return got == "finding_bile_acids", got


def case_a_key_holding_the_short_names_words_keeps_them():
    t = f"conjecture_{SHORT}_again"
    got = names.topic(name(t), SHORT)
    return got == t, got


def case_another_goals_name_is_none():
    got = (names.topic(name("data_x", short="survey_r2"), SHORT), names.topic(name("data_x"), "survey_r2"))
    return got == (None, None), got


def case_a_name_without_a_version_is_none():
    got = names.topic(f"qa_member_researcher_{SHORT}_data_x", SHORT)
    return got is None, got


def case_the_version_is_read():
    got = (names.version(name("data_x", v=12)), names.version("no_version"))
    return got == (12, 0), got


GOAL = f"qa_member_principal_{SHORT}_goal_v1"


def art(topic, goal=GOAL, short=SHORT, **extra):
    return {"artifact": {"name": name(topic, short=short), "type": "Data", "serves_goals": [f"@{goal}"], **extra}}


def case_identity_is_the_goal_served_and_its_topic():
    got = (names.identity(art("data_x"), {GOAL: SHORT}),
           names.identity({"artifact": {"name": GOAL, "type": "ResearchGoal"}}, {GOAL: SHORT}))
    return got == ((GOAL, "data_x"), (GOAL, "goal")), got


def case_another_goals_artifact_is_never_this_goals():
    """Goal `study`, and goal `other_study`, whose short name ends in study's: an artifact of
    `other_study` is read under its own short name, never as study's."""
    goals = {"qa_member_principal_study_goal_v1": "study", "qa_member_principal_other_study_goal_v1": "other_study"}
    other = art("data_x", goal="qa_member_principal_other_study_goal_v1", short="other_study")
    got = names.identity(other, goals)
    return got == ("qa_member_principal_other_study_goal_v1", "data_x"), got


def case_no_goal_an_unknown_goal_or_two_goals_is_none():
    a = art("data_x")
    none_named = {"artifact": {k: v for k, v in a["artifact"].items() if k != "serves_goals"}}
    two = art("data_x")
    two["artifact"]["serves_goals"] = [f"@{GOAL}", "@qa_member_principal_y_goal_v1"]
    got = (names.identity(none_named, {GOAL: SHORT}), names.identity(a, {}), names.identity(two, {GOAL: SHORT}))
    return got == (None, None, None), got


def case_the_run_goal_is_read_from_publishing_json():
    with tempfile.TemporaryDirectory() as tmp:
        run = pathlib.Path(tmp)
        absent = names.run_goal(run)
        (run / "publishing.json").write_text(json.dumps({"goal_short_name_default": SHORT}))
        before = names.run_goal(run)
        (run / "publishing.json").write_text(json.dumps({"goal_short_name_default": SHORT, "published_goal_name": GOAL}))
        got = (absent, before, names.run_goal(run))
    return got == (None, (None, SHORT), (GOAL, SHORT)), got


CASES = [
    ("a pointer is not the table it copies", case_a_pointer_is_not_the_table_it_copies),
    ("report, main_report, technical_report and a case-report source are distinct", case_the_report_topics_are_distinct),
    ("an account with underscores is read", case_an_account_with_underscores_is_read),
    ("a key holding the short name's words keeps them", case_a_key_holding_the_short_names_words_keeps_them),
    ("another goal's name has no topic under this goal", case_another_goals_name_is_none),
    ("a name without _v<N> has no topic", case_a_name_without_a_version_is_none),
    ("the version is read", case_the_version_is_read),
    ("identity is the goal served and its topic under that goal's short name", case_identity_is_the_goal_served_and_its_topic),
    ("another goal's artifact is never this goal's, whatever their short names share", case_another_goals_artifact_is_never_this_goals),
    ("no goal, an unknown goal or two goals has no identity", case_no_goal_an_unknown_goal_or_two_goals_is_none),
    ("the run's goal and short name are read from publishing.json", case_the_run_goal_is_read_from_publishing_json),
]


def main():
    ok = 0
    for label, fn in CASES:
        good, detail = fn()
        ok += good
        print(f"  [{'ok ' if good else 'FAIL'}] {label}")
        if not good:
            print(f"         {detail}")
    print(f"\n  names.py: {ok}/{len(CASES)}")
    return 0 if ok == len(CASES) else 1


if __name__ == "__main__":
    sys.exit(main())
