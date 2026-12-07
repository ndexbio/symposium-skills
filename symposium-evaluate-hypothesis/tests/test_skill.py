"""Offline checks of what evaluate-hypothesis ships: the statements SKILL.md, RECORD.md, HYP-EVAL.md
and EVAL-REPORT.md make about the run, the goal chooser and its three requests, the goal, what the
run publishes, and the minimum Symposium version with its boilerplate. Each case reads the skill's
own files only.

    python3 tests/test_skill.py

Standard library only; exits 0 when every case passes.
"""

import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
SKILL = "symposium-evaluate-hypothesis"
CALL_SITES = ["hyp_eval.corpus", "hyp_eval.output", "hyp_eval.prior"]

# reference/RECORD.md, "The artifacts": topic -> (type, member, publishing role); a topic with
# `<key>` or `<id>` is matched by its pattern
TOPICS = [
    (r"claim_set", "ClaimSet", "methodologist", "hypothesize"),
    (r"pointer_[a-z0-9_]+", "the corpus artifact's type", "librarian", "importer"),
    (r"analysis_appraisal", "Analysis", "analyst", "researcher"),
    (r"data_appraisal", "Data", "analyst", "researcher"),
    (r"claim_c\d+", "Argument", "analyst", "researcher"),
    (r"challenge_c\d+", "Argument", "skeptic", "critic"),
    (r"defect_c\d+", "Message", "skeptic", "critic"),
    (r"adjudication_c\d+", "Argument", "adjudicator", "researcher"),
    (r"verdict", "Argument", "adjudicator", "researcher"),
    (r"proposed_tests", "NonGroundable", "methodologist", "hypothesize"),
    (r"report", "NonGroundable", "adjudicator", "scout"),
]
# reference/RECORD.md, "The tables"
TABLES = {"claims": ["claim_id", "type", "importance", "diagnosticity", "rival", "builds_on", "statement",
                     "scope", "expected_if_true", "counts_against"],
          "rivals": ["rival_id", "statement", "separating_observation"],
          "items": ["item_id", "claim_id", "pointer", "direction", "evidence_kind", "tier", "contrast",
                    "severity", "independence_group", "retraction_status", "reason"],
          "decisions": ["claim_id", "importance", "final_verdict", "final_certainty", "adopted",
                        "skeptic_agreed_unseen", "tier_basis"],
          "gaps": ["claim_id", "gap"],
          "tests": ["rank", "claim_id", "rival", "system", "intervention", "readout", "if_true", "if_false", "rules_out"],
          "abstentions": ["claim_id", "reason"]}
# reference/RECORD.md, "The values"
VALUES = ["supported", "partially_supported", "contradicted", "mixed", "not_tested",
          "very_low", "low", "moderate", "high", "must_hold", "should_hold", "nice_to_hold",
          "establishing", "supporting_only", "none", "for", "against", "neutral", "contests", "qualifies",
          "refuted", "weakened", "stands", "evidence_for", "no_establishing_against", "establishing_evidence_against",
          "relationship", "context", "mechanism", "reversal", "premise",
          "experimental", "observational", "mechanistic", "review",
          "retracted", "corrected", "expression_of_concern",
          "partial_coverage", "must_hold_contradicted", "proxy_only", "rival_not_separated",
          "low_diagnosticity", "premise_unverified", "conflicting_evidence", "corpus_gap",
          "accept", "reject", "pursue", "pursue_to_discriminate", "deprioritize", "abstain"]


def text(path):
    return " ".join((ROOT / path).read_text(encoding="utf-8").split())


def missing_in(path, need):
    s = text(path)
    return [p for p in need if p not in s]


def stated_requests():
    """{call site: request} of the JSON blocks SKILL.md states."""
    raw = (ROOT / "SKILL.md").read_text(encoding="utf-8")
    out = {}
    for block in re.findall(r"```json\n(.*?)```", raw, re.S):
        q = json.loads(block)
        out[q.get("call_site")] = q
    return out


def case_run_is_kept_by_symposium():
    """SKILL.md, "The run, and its working file": `run start` with retention 14 and 21, its fields,
    its status labels and a finished run."""
    m = missing_in("SKILL.md", [
        "`/symposium run start --skill symposium-evaluate-hypothesis --short-name <short_name> --retain-unfinished 14 --retain-finished 21`",
        "The short name is lowercase letters and digits joined by underscores; where `run start` refuses one, correct it and run it again.",
        "Runs are kept 14 days unfinished and 21 finished",
        "`roster`, a list of `{role, handle, publishing_role}`, one per role, and `admin`",
        "Its `status` is one of `intake`, `roster`, `claims`, `evidence`, `judging`, `challenge`, `verdict`, `report`, `closed`.",
        "**`publishing.json`** is written by Symposium's `publishing` commands",
        "Every file the run writes goes there"])
    return not m, m or "phrases present"


def case_symposium_is_found_by_invoking_it():
    m = missing_in("SKILL.md", ["**Symposium is a skill, found by invoking it.** Run `/symposium --help --check-min-version <min_symposium_skill_ver>` first",
                                "a search of the path or of this project's skills folder does not find it",
                                "before you read or write anything."])
    return not m, m or "phrases present"


def case_the_minimum_symposium_version_and_its_check():
    """SKILL.md, "Before you start": the declared minimum Symposium skill version on one line, a
    plain MAJOR.MINOR.PATCH, immediately before the boilerplate, which is word for word the same in
    every skill built on Symposium."""
    s = text("SKILL.md")
    value = "**Minimum Symposium skill version (`min_symposium_skill_ver`):** `0.4.2`"
    p1 = "**Symposium is a skill, found by invoking it.** Run `/symposium --help --check-min-version <min_symposium_skill_ver>` first, with the value on the line above. Symposium is installed as a skill of the user's or the project's, not a command on the path, so a search of the path or of this project's skills folder does not find it. Only where `/symposium --help` cannot run is the **Symposium skill** missing; it is required. Say so, and point the user at **https://github.com/ndexbio/symposium/releases** to install it alongside this one."
    p2 = "**Symposium checks its own version, as a warning only.** Its output's `version_check.statement` begins `Version success` or `Version mismatch`, the two outcomes it gives. On `Version mismatch`, give the user the statement as a warning and go on. On `Version success`, or where the output carries neither statement, go on."
    declared = re.findall(r"\*\*Minimum Symposium skill version \(`min_symposium_skill_ver`\):\*\* `([^`]*)`", s)
    problems = []
    if len(declared) != 1 or not re.fullmatch(r"\d+\.\d+\.\d+", declared[0]):
        problems.append(f"the value line: {declared}")
    if f"{value} {p1} {p2}" not in s:
        problems.append("the value line, then the boilerplate, word for word")
    return not problems, problems or "present"


def case_three_call_sites_and_their_requests():
    """SKILL.md: the goal chooser alone finds communities and goals; three requests, each with the
    fields the prose states, `hyp_eval.corpus` naming the corpus skill the user chose; the intake
    order."""
    m = missing_in("SKILL.md", [
        "**The goal chooser is the only way the run finds a community or a goal:** before a community is captured, read nothing in it, and list no community's goals yourself.",
        "Each runs `goal-chooser capture` also where the user's prompt already names all it asks",
        "**The order at intake:** the hypothesis; the corpus skill, then `hyp_eval.corpus`; `hyp_eval.output`, then the similar-evaluation stop; then `hyp_eval.prior`; then `publishing start`."])
    reqs = stated_requests()
    if sorted(reqs) != sorted(CALL_SITES):
        m.append(f"call sites {sorted(map(str, reqs))}")
    want = {"hyp_eval.corpus": dict(skill="<corpus skill>", goal_filter={}, access="read", communities="one_or_more",
                                    new_community=False, goals_per_community="one_or_more"),
            "hyp_eval.output": dict(skill=SKILL, access="publish", communities="exactly_one", new_community=True,
                                    goals_per_community="none"),
            "hyp_eval.prior": dict(skill=SKILL, goal_filter={"mode": "hyp_eval"}, access="read", communities="zero_or_one",
                                   new_community=False, goals_per_community="zero_or_one")}
    for site, fields in want.items():
        q = reqs.get(site, {})
        if not str(q.get("purpose") or "").strip():
            m.append(f"{site}: no purpose")
        for k, v in fields.items():
            if q.get(k) != v:
                m.append(f"{site}: {k} {q.get(k)!r}")
    return not m, m or "three requests, as stated"


def case_corpus_skill_question_and_no_other_skills_properties():
    """SKILL.md: the corpus skill question with its default and the clearing it allows; the corpus
    recorded as `corpus_sources`; the prose names no property another skill sets."""
    m = missing_in("SKILL.md", [
        '"Which skill made the research goals to evaluate against? The default is `symposium-curate-data`; clear it to choose from every research goal, of any skill."',
        "Record the answer in `run.json` as `corpus_skill` the moment it is given, before the call site runs: a skill name, or empty.",
        "where the user cleared it, leave `skill` out, and the chooser lists every research goal",
        "`corpus_sources`, a list of `{community, goal, skill}`",
        "/symposium graph --goal <goal> --user-context <user_context>"])
    shipped = " ".join(text(p) for p in ["SKILL.md", "reference/HYP-EVAL.md", "reference/EVAL-REPORT.md", "reference/RECORD.md"])
    for foreign in ("curate_data", "corpus_index", "mode: analyze", "pub_<key>", "passages_<key>"):
        if foreign in shipped:
            m.append(f"names {foreign!r}")
    return not m, m or "phrases present"


def case_similar_evaluation_stop():
    m = missing_in("SKILL.md", [
        "### A similar evaluation stops the run",
        "Where one evaluates the same hypothesis — the same statement, or one judged to ask the same thing — or carries the same short name",
        "- **Build on it** — recorded as `prior_evaluation`",
        "- **A new run, under a short name of its own**",
        "- **Stop.**", "Nothing is read, drafted or published before the user chooses.",
        "The check runs where the eval community already exists; a community the run founds holds no evaluation, and the check does not apply."])
    return not m, m or "phrases present"


def case_publishing_through_symposium():
    """SKILL.md: `publishing start` with `--role-types`, every submission through `publishing
    publish` naming its member, the goal after the roster, `publishing finish` after the report."""
    m = missing_in("SKILL.md", [
        'write `{"hypothesize": ["ClaimSet"]}` to `role_types.json` in the run\'s folder',
        "--goal-name-property short_name --gate-handle <admin> --role-types <run folder>/role_types.json`",
        "`/symposium publishing publish --skill symposium-evaluate-hypothesis --publisher-handle <member> --role <publishing role> <artifact.json>`",
        "Nothing is published with Symposium's own `publish`, and nothing as the admin.",
        "Once the roster is approved and the six members have joined, activate the step `open_goal`",
        "the Lead submits the goal under `principal`",
        "`/symposium publishing finish --skill symposium-evaluate-hypothesis --publisher-handle <Adjudicator>`",
        "| `mode` | `hyp_eval` |", "**Every other artifact names that goal alone in `serves_goals`.**",
        "**[reference/RECORD.md](reference/RECORD.md) fixes every artifact the run publishes**"])
    return not m, m or "phrases present"


def case_record_md_fixes_each_artifact():
    """RECORD.md states each artifact's type, member, role and topic, every table's columns and
    every value."""
    rec = (ROOT / "reference/RECORD.md").read_text(encoding="utf-8")
    flat = " ".join(rec.split())
    m = []
    rows = re.findall(r"^\| ([^|]+) \| (`[A-Za-z]+`|the corpus artifact's type)[^|]*\| (\w+), `(\w+)` \| `([^`]+)` \|", rec, re.M)
    stated = {topic: (type_.strip("`"), member.lower(), role) for _, type_, member, role, topic in rows}
    for pat, type_, member, role in TOPICS:
        topic = next((t for t in stated if re.fullmatch(pat, t.replace("<key>", "smith_2021_fxr").replace("<id>", "c3"))), None)
        if topic is None:
            m.append(f"no row for {pat}")
        elif stated[topic] != (type_, member, role):
            m.append(f"{topic}: {stated[topic]}, expected {(type_, member, role)}")
    for t, cols in TABLES.items():
        m += [f"column {c} of {t}" for c in cols if f"`{c}`" not in flat]
    m += [f"value {v}" for v in VALUES if f"`{v}`" not in flat]
    for p in ["`corpus_community`, `corpus_goal` and `corpus_artifact`", "`<server>/v1/communities/<community>/artifacts/<artifact name>`",
              "Its header declares `groundable: false`", "`--role-types`: `{\"hypothesize\": [\"ClaimSet\"]}`",
              "**Copy by script, and compare.**", "Every table is CSV text in its property, reached through a Content named `<property>_csv`."]:
        if p not in flat:
            m.append(p)
    return not m, m or "every artifact, table and value stated"


def case_hyp_eval_publishes_in_layers():
    m = missing_in("reference/HYP-EVAL.md", [
        "**goal → claim set → pointers → appraisal (the Analysis, then its output) → claim Arguments → challenges and defect Messages → revisions and criteria corrections → the Adjudicator's own claim Arguments, where there are any → verdict → proposed tests → report.**",
        "publish with `publishing publish --publisher-handle <your member>`",
        "| **Methodologist** | `hypothesize` |", "`claim_set`, a `ClaimSet`",
        "`analysis_appraisal` and its output `data_appraisal`",
        "a superseding `ClaimSet` whose rationale names the claim",
        "[RECORD.md](RECORD.md), \"Pointers\""])
    return not m, m or "phrases present"


def case_eval_report_closes_the_run():
    m = missing_in("reference/EVAL-REPORT.md", [
        "Record the file's full path in `run.json` as `report_file`",
        "`/symposium publishing finish --skill symposium-evaluate-hypothesis --publisher-handle <Adjudicator>`, then `/symposium run finish --skill symposium-evaluate-hypothesis`",
        "`<user home>/.symposium-evaluate-hypothesis/runs/<short name>_<created>/`",
        "**The claim set's type** — `ClaimSet`"])
    return not m, m or "phrases present"


def case_inputs_ask_and_the_team_waits_for_the_roster():
    """SKILL.md: the inputs ask first, the user names a community to be created, capture comes
    before founding, a capture that leaves no choice writes its response at once, and the team is
    invited after the roster."""
    m = missing_in("SKILL.md", [
        "**The inputs ask first.** The corpus skill question, where the prompt names no skill, waits for the user's answer: the default is offered, never assumed.",
        "Each goal-chooser dialog waits for the user wherever `capture` leaves a choice, and writes the response from the user's answer. Where `capture` leaves none (the prompt names all it asks, and what matches is exactly what the request allows), the dialog says what is used and writes the response at once, after its own `capture`. No response is written without its call site's `capture` run first, in this run's folder. Every call site ends with its response written, and nothing in its communities is read before; what was captured is read only with `goal-chooser response`.",
        "A community to be created is the one the user names; the run never names one.",
        "Past the inputs, everything else runs through.",
        "Otherwise ask, and wait for the answer:",
        "**Capture first.** Run the call site before anything is founded.",
        "Once the response is written, found it with its admin alone; the team's members are invited only after the roster is approved."])
    return not m, m or "phrases present"


def case_run_json_is_written_as_each_answer_is_given():
    """SKILL.md: `corpus_skill` recorded the moment it is given, `status` set as each stage begins,
    run.json never saved up."""
    m = missing_in("SKILL.md", [
        "Record the answer in `run.json` as `corpus_skill` the moment it is given, before the call site runs: a skill name, or empty.",
        "Set `status` as the run reaches each stage: `intake` at once after `run start`, and each later label as its stage begins. `run.json` is written as each answer is given, never saved up for later."])
    return not m, m or "phrases present"


def case_the_prior_call_site_runs_every_time():
    """SKILL.md: `hyp_eval.prior` runs in every run, after the similar-evaluation check."""
    m = missing_in("SKILL.md", [
        "The call site `hyp_eval.prior` runs in every run, whether or not the similar-evaluation stop found one.",
        "It runs after the similar-evaluation check, as the intake order sets out."])
    return not m, m or "phrases present"


def case_a_run_reads_only_its_own_communities():
    """SKILL.md, "What it reads": a run never opens another community's record."""
    m = missing_in("SKILL.md", [
        "A run reads only what its call sites captured: the corpus goals' graphs, the eval community, and the earlier evaluation `hyp_eval.prior` captured, where there is one. It never opens another community's record, its record copy, its member folders or its files, for any purpose: another evaluation seen before the claim set is preregistered would steer it. How each artifact is built comes from `RECORD.md` and Symposium's documents, never from another run's artifacts."])
    return not m, m or "phrases present"


def case_the_goal_text_is_the_hypothesis_alone():
    """HYP-EVAL.md, RECORD.md and SKILL.md put the hypothesis alone in the goal's `text` and the
    framing in its `description`."""
    need = {"reference/HYP-EVAL.md": "its `text` the hypothesis as stated, word for word and nothing else; its `description` the scope",
            "reference/RECORD.md": "`text`, the hypothesis word for word and nothing else; `description`, the scope",
            "SKILL.md": "its `text` the hypothesis word for word and nothing else, its `description` the framing"}
    m = [f for f, p in need.items() if p not in text(f)]
    return not m, m or "phrases present"


def case_the_integration_rule_and_the_verdict_s_values():
    """HYP-EVAL.md, phase 9: refuted needs establishing evidence at moderate or high certainty, and a
    low-certainty contradiction weakens; a refutation rests on establishing evidence against.
    RECORD.md: the `basis` values, `tier_basis` `none` for a claim not tested, booleans unquoted,
    and `defect_<id>` naming a claim."""
    m = missing_in("reference/HYP-EVAL.md", [
        "1. A must-hold claim is *contradicted* on establishing evidence at *moderate* or *high* certainty → the hypothesis is **refuted**.",
        "2. A should-hold claim is *contradicted*, a must-hold claim is contradicted on supporting-only evidence or at *low* certainty, or a must-hold claim is *mixed* at *moderate* or *high* certainty →",
        "the outcome rests on **establishing evidence against** a claim it decides on (a refutation always does)"])
    m += missing_in("reference/RECORD.md", [
        "`evidence_for`, `no_establishing_against`, `establishing_evidence_against`",
        "`establishing`, `supporting_only`, or `none` where the claim is not tested",
        "| `relation_decided`, `mechanism_decided` | `true` or `false`, as JSON booleans, unquoted |",
        "`<id>` is a claim's id in lowercase (`c3`); a defect report takes the id of the claim whose Argument or `items` rows hold the defect (`defect_c2`)."])
    return not m, m or "phrases present"


def case_adopted_names_the_argument():
    """RECORD.md: `adopted` names the Argument by its own address, none of its Objects."""
    m = missing_in("reference/RECORD.md", [
        "| `adopted` | the Argument adopted, by its own address, as a link: `[<claim>](@<name>)`, naming the Argument and none of its Objects; the verdict's Grounds are what cite its primary Assertion |"])
    return not m, m or "phrases present"


CASES = [
    ("the minimum Symposium version, and the boilerplate that checks it", case_the_minimum_symposium_version_and_its_check),
    ("the run is kept by Symposium's `run` commands, retention 14 and 21", case_run_is_kept_by_symposium),
    ("Symposium is found by invoking `/symposium --help`, before `run start`", case_symposium_is_found_by_invoking_it),
    ("three call sites, each request with the fields the prose states", case_three_call_sites_and_their_requests),
    ("the corpus skill question, and no property another skill sets", case_corpus_skill_question_and_no_other_skills_properties),
    ("a similar evaluation in an existing eval community stops the run with three choices", case_similar_evaluation_stop),
    ("publishing goes through Symposium's commands, `ClaimSet` registered", case_publishing_through_symposium),
    ("RECORD.md fixes each artifact, table and value", case_record_md_fixes_each_artifact),
    ("HYP-EVAL.md publishes in layers, each artifact by its topic", case_hyp_eval_publishes_in_layers),
    ("EVAL-REPORT.md closes the run through Symposium", case_eval_report_closes_the_run),
    ("the inputs ask first; the community is founded after capture, the team after the roster", case_inputs_ask_and_the_team_waits_for_the_roster),
    ("run.json is written as each answer is given", case_run_json_is_written_as_each_answer_is_given),
    ("`hyp_eval.prior` runs in every run, after the similar check", case_the_prior_call_site_runs_every_time),
    ("a run reads only its own communities", case_a_run_reads_only_its_own_communities),
    ("the goal's text is the hypothesis alone; its description the framing", case_the_goal_text_is_the_hypothesis_alone),
    ("the integration rule, the verdict's basis, tiers, booleans and defect names", case_the_integration_rule_and_the_verdict_s_values),
    ("`adopted` names the Argument by its own address", case_adopted_names_the_argument),
]


def main():
    bad = 0
    for label, case in CASES:
        ok, detail = case()
        bad += not ok
        print(f"  [{'ok ' if ok else 'BAD'}] {label}" + ("" if ok else f": {detail}"))
    print(f"\n  skill: {len(CASES) - bad}/{len(CASES)}")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
