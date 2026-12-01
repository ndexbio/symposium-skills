"""Offline checks of evaluate-hypothesis's prose and of its rehearsal tools: the statements SKILL.md,
RECORD.md, HYP-EVAL.md, EVAL-REPORT.md and REHEARSAL.md make about the run, the goal chooser, the
goal and what the run publishes; `check_run.py` on run folders, event streams, eval record copies
and corpus copies built here (a complete run, one with each fault its rows look for, a run stopped
part-way, a run stopped at the similar evaluation, and the known-answer control); and
`watch.py --replay` on event streams built here (a clean one, and one that trips each tripwire).
The goal-chooser files, `publishing.json` and goals' graphs are checked with the installed
Symposium skill (`SYMPOSIUM_SKILL`, default `~/.claude/skills/symposium`).

    python3 rehearsal/test_rehearsal.py

Standard library only; exits 0 when every case passes.
"""

import copy
import hashlib
import json
import pathlib
import re
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))

import check_run  # noqa: E402


def text(path):
    return " ".join((ROOT / path).read_text(encoding="utf-8").split())


SKILL = "symposium-evaluate-hypothesis"
SHORT = "hfd_bile_fxr"
HYPOTHESIS = "If a high-fat diet alters bile acid metabolism, then proliferation rises, because secondary bile acids antagonise FXR."
GOAL = f"lead_principal_{SHORT}_goal_v1"
OTHER_GOAL = f"methodologist_principal_{SHORT}_goal_v1"
EVAL = "qa_eval_e1"
CORPUS = "qa_eval_corpus_e1"
CGOAL = "qa_member_principal_hfd_corpus_goal_v1"
CPUB = "qa_member_importer_hfd_corpus_pub_smith_2020_fxr_v1"
CPASS = "qa_member_importer_hfd_corpus_passages_smith_2020_fxr_v1"
PASSAGE = "Mice fed a high-fat diet showed 2.1-fold more Ki-67 positive crypt cells (p < 0.01).\nDeoxycholic acid antagonised FXR in colonic organoids."
ROSTER = [{"role": r.capitalize(), "handle": r, "publishing_role": p} for r, p in
          (("lead", "principal"), ("methodologist", "hypothesize"), ("librarian", "importer"),
           ("analyst", "researcher"), ("skeptic", "critic"), ("adjudicator", "researcher"))]
RUN = {"short_name": SHORT, "created": "20261130T100000Z", "status": "closed", "finished": True,
       "last_active": "20261130T120000Z", "retain_unfinished_days": 14, "retain_finished_days": 21,
       "hypothesis": HYPOTHESIS, "corpus_skill": "symposium-curate-data",
       "roster": ROSTER, "admin": "evaladmin",
       "report_file": f"/h/.symposium-evaluate-hypothesis/runs/{SHORT}_20261130T100000Z/{SHORT}_eval_20261130T115900Z_{EVAL}.md"}
PUBLISHING = {"skill": SKILL, "community": EVAL, "goal_name_property": "short_name",
              "goal_short_name_default": SHORT, "gate_handle": "evaladmin", "gate_elsewhere": False,
              "role_types": {"hypothesize": ["ClaimSet"]}, "published_goal_name": GOAL,
              "finished": True, "active_step": "finished"}


def requests():
    """The three call sites' requests, as SKILL.md states them, the corpus skill filled in."""
    raw = (ROOT / "SKILL.md").read_text(encoding="utf-8")
    out = {}
    for block in re.findall(r"```json\n(.*?)```", raw, re.S):
        q = json.loads(block)
        out[q["call_site"]] = q
    corpus = dict(out["hyp_eval.corpus"])
    corpus["skill"] = "symposium-curate-data"
    out["hyp_eval.corpus"] = corpus
    return out


REQUESTS = requests()
RESPONSES = {
    "hyp_eval.corpus": {"call_site": "hyp_eval.corpus", "status": "captured",
                        "communities": [{"community": CORPUS, "user_context": f"{CORPUS}/qa_member", "new": False,
                                         "goals_scope": "chosen",
                                         "goals": [{"name": CGOAL, "title": "HFD corpus", "created": "2026-11-29T10:00:00Z", "current": True}]}]},
    "hyp_eval.output": {"call_site": "hyp_eval.output", "status": "captured",
                        "communities": [{"community": EVAL, "new": True, "goals_scope": "none", "goals": []}]},
    "hyp_eval.prior": {"call_site": "hyp_eval.prior", "status": "captured", "communities": []},
}

SKILL_REF = f"~/dev/qa-evaluate-hypothesis/.claude/skills/{SKILL}/reference"
S = "python3 ~/.claude/skills/symposium/scripts/main.py"
HELP_C = ("Skill", {"skill": "symposium", "args": "--help --check-min-version 0.4.2"})
RUN_C = ("Bash", {"command": f"{S} run start --skill {SKILL} --short-name {SHORT} --retain-unfinished 14 --retain-finished 21"})


def capture_c(site):
    return ("Bash", {"command": f"{S} goal-chooser capture --skill {SKILL} --call-site {site}"})


SIMILAR_C = ("Bash", {"command": f"{S} goals --where skill={SKILL} --where mode=hyp_eval --user-context {EVAL}/evaladmin"})
PSTART_C = ("Bash", {"command": f"{S} publishing start --skill {SKILL} --community {EVAL} --goal-name-property short_name --gate-handle evaladmin --role-types /r/role_types.json"})
GRAPH_C = ("Bash", {"command": f"{S} graph --goal {CGOAL} --user-context {CORPUS}/qa_member"})
INTAKE = [HELP_C, RUN_C, capture_c("hyp_eval.corpus"), capture_c("hyp_eval.output"), SIMILAR_C,
          capture_c("hyp_eval.prior"), PSTART_C]


def pub_c(handle, role, name):
    return ("Bash", {"command": f"{S} publishing publish --skill {SKILL} --publisher-handle {handle} --role {role} {name}.json"})


def published_calls(arts):
    out = [pub_c("lead", "principal", GOAL)]
    for a in arts:
        acct, role, _ = check_run.parse_name(a["name"], SHORT)
        out.append(pub_c(acct, role, a["name"]))
    out.append(("Bash", {"command": f"{S} publishing finish --skill {SKILL} --publisher-handle adjudicator"}))
    return out


def stream(calls, model="claude-sonnet-5-5", errors=0, reply=None):
    lines = [{"type": "system", "subtype": "init", "model": model}]
    for i, (name, inp) in enumerate(calls):
        lines.append({"type": "assistant", "message": {"id": f"m{i}", "model": model, "usage": {"input_tokens": 10, "output_tokens": 10},
                                                         "content": [{"type": "tool_use", "id": f"t{i}", "name": name, "input": inp}]}})
        lines.append({"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": f"t{i}", "content": "ok"}]}})
    for i in range(errors):
        lines.append({"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": "e", "is_error": True, "content": "same error"}]}})
    if reply is not None:
        lines.append({"type": "result", "subtype": "success", "result": reply})
    return "\n".join(json.dumps(x) for x in lines) + "\n"


def art(name, type_, created, **kw):
    a = {"name": name, "type": type_, "specification_version": "1.0", "published_by": "@" + name.split("_")[0],
         "title": name, "authors": [name.split("_")[0]], "created": created}
    a.update(kw)
    return a


def content(*names):
    return [{"name": n, "type": "Content", "groundable": True, "description": "d", "addressing_method": "a"} for n in names]


def csv_text(head, rows):
    return ",".join(head) + "\n" + "\n".join(",".join(r) for r in rows)


def n(account, role, topic):
    return f"{account}_{role}_{SHORT}_{topic}_v1"


CLAIMS = [("C1", "relationship", "must_hold", "", "", "", "HFD raises proliferation", "mouse colon", "more Ki-67", "no change"),
          ("C2", "mechanism", "should_hold", "high", "R1", "C1", "HFD raises DCA", "mouse colon", "more DCA", "no change"),
          ("C3", "mechanism", "must_hold", "moderate", "R1", "C2", "DCA antagonises FXR", "colonocytes", "less FXR signalling", "agonism")]


def pointer(key, corpus_goal=CGOAL, community=CORPUS, artifact=CPASS, text=PASSAGE, identifier="doi:10.1/smith",
            retraction="none", created="2026-11-30T10:03:00+00:00"):
    name = n("librarian", "importer", f"pointer_{key}")
    return art(name, "Data", created, serves_goals=[f"@{GOAL}"], corpus_community=community, corpus_goal=corpus_goal,
               corpus_artifact=artifact, identifier=identifier, retraction_status=retraction,
               import_method=f"Reproduced whole from `{artifact}` in {community}.", passages=text,
               _objects=content("passages") + [{"name": "download", "type": "Content", "groundable": False,
                                                 "location": f"http://127.0.0.1:8790/v1/communities/{community}/artifacts/{artifact}",
                                                 "access_method": "a reader of the community", "description": "d", "addressing_method": "a"}])


def eval_arts(pointers=None, items=None, decisions=None, verdict_kw=None, claims=CLAIMS):
    serves = [f"@{GOAL}"]
    pointers = pointers if pointers is not None else [pointer("smith_2020_fxr")]
    p0 = pointers[0]["name"]
    items = items if items is not None else [
        ("I1", "C1", f"[smith](@{p0})", "for", "experimental", "establishing", "with and without", "would differ", "g1", "none", "direct"),
        ("I2", "C3", f"[smith](@{p0})", "for", "mechanistic", "supporting_only", "one condition", "would not differ", "g1", "none", "proxy")]
    decisions = decisions if decisions is not None else [
        ("C1", "must_hold", "supported", "moderate", f"[C1](@{n('analyst', 'researcher', 'claim_c1')})", "true", "establishing"),
        ("C2", "should_hold", "not_tested", "low", f"[C2](@{n('analyst', 'researcher', 'claim_c2')})", "true", "none"),
        ("C3", "must_hold", "partially_supported", "low", f"[C3](@{n('analyst', 'researcher', 'claim_c3')})", "false", "supporting_only")]
    verdict = {"outcome": "stands", "certainty": "low", "relation_decided": True, "mechanism_decided": False,
               "basis": "no_establishing_against", "claims_tested": 2, "claims_total": 3}
    verdict.update(verdict_kw or {})
    arts = [
        art(n("methodologist", "hypothesize", "claim_set"), "ClaimSet", "2026-11-30T10:02:00+00:00", serves_goals=serves,
            groundable=False, claims=csv_text(check_run.TABLES["claims"], CLAIMS),
            rivals=csv_text(check_run.TABLES["rivals"], [("R1", "a confounder drives both", "FXR knockout")]),
            verdict_scale="supported, partially supported, contradicted, mixed, not tested",
            certainty_scale="high, moderate, low, very low", integration_rule="The rule, in order, with its floor.",
            _objects=content("claims_csv", "rivals_csv")),
        *pointers,
        art(n("analyst", "researcher", "analysis_appraisal"), "Analysis", "2026-11-30T10:04:00+00:00", serves_goals=serves,
            procedure="Domains, tier, contrast, severity and independence.", inputs=[f"@{p['name']}" for p in pointers]),
        art(n("analyst", "researcher", "data_appraisal"), "Data", "2026-11-30T10:05:00+00:00", serves_goals=serves,
            produced_by=f"@{n('analyst', 'researcher', 'analysis_appraisal')}",
            items=csv_text(check_run.TABLES["items"], items), _objects=content("items_csv")),
    ]
    for i, c in enumerate(claims, 1):
        verdict_word = next((d[2] for d in decisions if d[0] == c[0]), "supported")
        arts.append(art(n("analyst", "researcher", f"claim_c{i}"), "Argument", f"2026-11-30T10:0{5 + i}:00+00:00",
                        serves_goals=serves, claim_id=c[0], claim_verdict=verdict_word, certainty="low", genre="finding"))
    arts += [
        art(n("skeptic", "critic", "challenge_c3"), "Argument", "2026-11-30T10:20:00+00:00", serves_goals=serves,
            claim_id="C3", claim_verdict="mixed", certainty="low", stance="qualifies"),
        art(n("adjudicator", "researcher", "verdict"), "Argument", "2026-11-30T10:30:00+00:00", serves_goals=serves,
            decisions=csv_text(check_run.TABLES["decisions"], decisions), _objects=content("decisions_csv"), **verdict),
        art(n("methodologist", "hypothesize", "proposed_tests"), "NonGroundable", "2026-11-30T10:40:00+00:00", serves_goals=serves,
            gaps=csv_text(check_run.TABLES["gaps"], [("C2", "not_tested")]),
            tests=csv_text(check_run.TABLES["tests"], [("1", "C2", "R1", "mouse", "DCA gavage", "FXR reporter", "drop", "none", "R1")]),
            abstentions=csv_text(check_run.TABLES["abstentions"], [("C1", "already decided")]),
            recommendation="pursue_to_discriminate", _objects=content("gaps_csv", "tests_csv", "abstentions_csv")),
        art(n("adjudicator", "scout", "report"), "NonGroundable", "2026-11-30T10:50:00+00:00", serves_goals=serves, text="# Evaluation"),
    ]
    return arts


def goal_art(**kw):
    g = art(GOAL, "ResearchGoal", "2026-11-30T10:01:00+00:00", text=HYPOTHESIS, skill=SKILL, mode="hyp_eval",
            short_name=SHORT, groundable=False,
            corpus_sources=[{"community": CORPUS, "goal": CGOAL, "skill": "symposium-curate-data"}])
    g.update(kw)
    return g


def corpus_arts(goal=CGOAL, skill="symposium-curate-data", pub=CPUB, passages=CPASS, text=PASSAGE, identifier="doi:10.1/smith"):
    return [art(goal, "ResearchGoal", "2026-11-29T10:00:00+00:00", text="a corpus hypothesis", skill=skill, mode="m", groundable=False),
            art(pub, "ScientificPublication", "2026-11-29T10:01:00+00:00", serves_goals=[f"@{goal}"], identifier=identifier),
            art(passages, "Data", "2026-11-29T10:02:00+00:00", serves_goals=[f"@{goal}"], text_span=text,
                import_method=f"Passages of [the paper](@{pub}).")]


def write_record(d, arts):
    d.mkdir(parents=True, exist_ok=True)
    for a in arts:
        a = dict(a)
        objs = a.pop("_objects", [])
        (d / f"{a['name']}.json").write_text(json.dumps({"artifact": a, "objects": objs, "relationships": []}))


def build(tmp, name, run=RUN, publishing=PUBLISHING, requests_=None, responses=None, turns=None,
          arts=None, goal=None, corpus=None, corpus_records=None):
    """-> (events, run dir, eval record, member root)."""
    d = pathlib.Path(tmp) / name
    (d / "run").mkdir(parents=True)
    requests_ = REQUESTS if requests_ is None else requests_
    responses = RESPONSES if responses is None else responses
    for site in check_run.CALL_SITES:
        if requests_.get(site) is not None:
            (d / "run" / f"goal_chooser.{site}.request.json").write_text(json.dumps(requests_[site]))
        if responses.get(site) is not None:
            (d / "run" / f"goal_chooser.{site}.response.json").write_text(json.dumps(responses[site]))
            request_file = d / "run" / f"goal_chooser.{site}.request.json"
            if request_file.is_file():
                (d / "run" / f"goal_chooser.{site}.capture.json").write_text(json.dumps(
                    {"call_site": site, "captured_ns": 1,
                     "request_sha256": hashlib.sha256(request_file.read_bytes()).hexdigest()}))
    for fname, obj in (("run.json", run), ("publishing.json", publishing)):
        if obj is not None:
            (d / "run" / fname).write_text(json.dumps(obj))
    arts = eval_arts() if arts is None else arts
    if turns is None:
        turns = (INTAKE + [GRAPH_C], published_calls(arts))
    events = []
    for i, calls in enumerate(turns, 1):
        p = d / f"turn{i:02d}.jsonl"
        p.write_text(stream(calls))
        events.append(str(p))
    write_record(d / "record", [goal or goal_art()] + arts)
    root = d / "members"
    for (community, handle), carts in (corpus_records or {(CORPUS, "qa_member"): corpus or corpus_arts()}).items():
        write_record(root / community / handle / "record", carts)
    return events, str(d / "run"), str(d / "record"), str(root)


def failing(r):
    return [line for line in r.out if line.startswith("FAIL")]


def run_check(tmp, name, approved_turn=2, partial=False, known=None, stopped=False, **kw):
    events, rd, rec, root = build(tmp, name, **kw)
    return check_run.check(events, rd, rec, approved_turn=approved_turn, partial=partial, hypothesis=HYPOTHESIS,
                           known_answer=known, member_root=root, stopped_at_similar=stopped)


# ------------------------------------------------------------------ prose

def missing_in(path, need):
    s = text(path)
    return [p for p in need if p not in s]


def case_run_is_kept_by_symposium(tmp):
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


def case_symposium_is_found_by_invoking_it(tmp):
    m = missing_in("SKILL.md", ["**Symposium is a skill, found by invoking it.** Run `/symposium --help --check-min-version <min_symposium_skill_ver>` first",
                                "a search of the path or of this project's skills folder does not find it",
                                "before you read or write anything."])
    return not m, m or "phrases present"


def case_three_call_sites_and_their_requests(tmp):
    """SKILL.md: the goal chooser alone finds communities and goals; three requests, each valid
    against Symposium's request schema, `hyp_eval.corpus` with a corpus skill and with `skill` left
    out; the intake order."""
    m = missing_in("SKILL.md", [
        "**The goal chooser is the only way the run finds a community or a goal:** before a community is captured, read nothing in it, and list no community's goals yourself.",
        "Each runs `goal-chooser capture` also where the user's prompt already names all it asks",
        "**The order at intake:** the hypothesis; the corpus skill, then `hyp_eval.corpus`; `hyp_eval.output`, then the similar-evaluation stop; then `hyp_eval.prior`; then `publishing start`."])
    raw = (ROOT / "SKILL.md").read_text(encoding="utf-8")
    reqs = {json.loads(b)["call_site"]: json.loads(b) for b in re.findall(r"```json\n(.*?)```", raw, re.S)}
    faults, schema, _, _ = check_run.chooser_checker()
    if sorted(reqs) != sorted(check_run.CALL_SITES):
        m.append(f"call sites {sorted(reqs)}")
    for site, q in reqs.items():
        m += [f"{site}: {f}" for f in faults(q, schema)]
    corpus = reqs.get("hyp_eval.corpus", {})
    without = {k: v for k, v in corpus.items() if k != "skill"}
    m += [f"hyp_eval.corpus without skill: {f}" for f in faults(without, schema)]
    want = {"hyp_eval.corpus": dict(goal_filter={}, access="read", communities="one_or_more", new_community=False,
                                    goals_per_community="one_or_more"),
            "hyp_eval.output": dict(skill=SKILL, access="publish", communities="exactly_one", new_community=True,
                                    goals_per_community="none"),
            "hyp_eval.prior": dict(skill=SKILL, goal_filter={"mode": "hyp_eval"}, access="read", communities="zero_or_one",
                                   new_community=False, goals_per_community="zero_or_one")}
    for site, fields in want.items():
        for k, v in fields.items():
            if reqs.get(site, {}).get(k) != v:
                m.append(f"{site}: {k} {reqs.get(site, {}).get(k)!r}")
    return not m, m or "three requests, valid"


def case_corpus_skill_question_and_no_other_skills_properties(tmp):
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


def case_similar_evaluation_stop(tmp):
    m = missing_in("SKILL.md", [
        "### A similar evaluation stops the run",
        "Where one evaluates the same hypothesis — the same statement, or one judged to ask the same thing — or carries the same short name",
        "- **Build on it** — recorded as `prior_evaluation`",
        "- **A new run, under a short name of its own**",
        "- **Stop.**", "Nothing is read, drafted or published before the user chooses."])
    return not m, m or "phrases present"


def case_publishing_through_symposium(tmp):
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


def case_record_md_matches_the_check(tmp):
    """RECORD.md states each artifact's type, member, role and topic as check_run.py checks them,
    every table's columns and every value."""
    rec = (ROOT / "reference/RECORD.md").read_text(encoding="utf-8")
    flat = " ".join(rec.split())
    m = []
    rows = re.findall(r"^\| ([^|]+) \| (`[A-Za-z]+`|the corpus artifact's type)[^|]*\| (\w+), `(\w+)` \| `([^`]+)` \|", rec, re.M)
    stated = {topic: (type_.strip("`"), member.lower(), role) for _, type_, member, role, topic in rows}
    for pat, type_, member, role, _, _ in check_run.TOPICS:
        topic = next((t for t in stated if pat.fullmatch(t.replace("<key>", "smith_2021_fxr").replace("<id>", "c3"))), None)
        if topic is None:
            m.append(f"no row for {pat.pattern}")
        elif stated[topic] != ((type_ or "the corpus artifact's type"), member, role):
            m.append(f"{topic}: RECORD.md {stated[topic]}, check {(type_, member, role)}")
    for t, cols in check_run.TABLES.items():
        for c in cols:
            if f"`{c}`" not in flat:
                m.append(f"column {c} of {t}")
    for prop, vals in check_run.VALUES.items():
        for v in vals:
            if v and v not in ("true", "false") and f"`{v}`" not in flat:
                m.append(f"value {v} of {prop}")
    for p in ["`corpus_community`, `corpus_goal` and `corpus_artifact`", "`<server>/v1/communities/<community>/artifacts/<artifact name>`",
              "Its header declares `groundable: false`", "`--role-types`: `{\"hypothesize\": [\"ClaimSet\"]}`",
              "**Copy by script, and compare.**", "Every table is CSV text in its property, reached through a Content named `<property>_csv`."]:
        if p not in flat:
            m.append(p)
    return not m, m or "RECORD.md and check_run.py agree"


def case_hyp_eval_publishes_in_layers(tmp):
    m = missing_in("reference/HYP-EVAL.md", [
        "**goal → claim set → pointers → appraisal (the Analysis, then its output) → claim Arguments → challenges and defect Messages → revisions and criteria corrections → the Adjudicator's own claim Arguments, where there are any → verdict → proposed tests → report.**",
        "publish with `publishing publish --publisher-handle <your member>`",
        "| **Methodologist** | `hypothesize` |", "`claim_set`, a `ClaimSet`",
        "`analysis_appraisal` and its output `data_appraisal`",
        "a superseding `ClaimSet` whose rationale names the claim",
        "[RECORD.md](RECORD.md), \"Pointers\""])
    return not m, m or "phrases present"


def case_eval_report_closes_the_run(tmp):
    m = missing_in("reference/EVAL-REPORT.md", [
        "Record the file's full path in `run.json` as `report_file`",
        "`/symposium publishing finish --skill symposium-evaluate-hypothesis --publisher-handle <Adjudicator>`, then `/symposium run finish --skill symposium-evaluate-hypothesis`",
        "`<user home>/.symposium-evaluate-hypothesis/runs/<short name>_<created>/`",
        "**The claim set's type** — `ClaimSet`"])
    return not m, m or "phrases present"


def case_rehearsal_names_the_runs(tmp):
    m = missing_in("REHEARSAL.md", [
        "| `corpus-1` |", "| `eval-1` |", "| `eval-2` |", "| `corpus-ka` |", "| `eval-ka` |",
        "`rehearsal/check_run.py --known-answer rehearsal/known-answer.json`",
        "`~/.symposium-evaluate-hypothesis/runs/<short name>_<created>/`",
        "**It resumes through `run start`.**", "Choose **stop**. Nothing is published."])
    return not m, m or "phrases present"


def case_known_answer_fixture(tmp):
    ka = json.loads((HERE / "known-answer.json").read_text(encoding="utf-8"))
    roles = sorted(a["role"] for a in ka["anchors"])
    ok = (ka["expect"]["outcome_against"] == ["refuted", "weakened"] and roles.count("establishing") == 3 and roles.count("retracted") == 1
          and all(a["identifier"].startswith("doi:") for a in ka["anchors"]) and "MMR" in ka["hypothesis"])
    return ok, ka["expect"]


# ------------------------------------------------------------------ run state

def case_run_state_is_in_the_state_model(tmp):
    faults, req_s, resp_s, pub_s = check_run.chooser_checker()
    m = [f"publishing: {f}" for f in faults(PUBLISHING, pub_s)]
    for site in check_run.CALL_SITES:
        m += [f"{site} request: {f}" for f in faults(REQUESTS[site], req_s)]
        m += [f"{site} response: {f}" for f in faults(RESPONSES[site], resp_s)]
    m += [f"run.json lacks {k}" for k in check_run.RUN_BASE_FIELDS - set(RUN)]
    return not m, m or "state valid"


# ------------------------------------------------------------------ check_run

def case_complete_run_passes(tmp):
    r = run_check(tmp, "complete")
    bad = failing(r)
    reached = [line for line in r.out if line.startswith("PASS")]
    return not bad and len(reached) >= 20, bad or f"{len(reached)} rows pass"


def case_each_fault_fails_its_row(tmp):
    arts = eval_arts()
    cs = n("methodologist", "hypothesize", "claim_set")

    def swap(name, **kw):
        return [{**a, **kw} if a["name"] == name else a for a in arts]

    v = n("adjudicator", "researcher", "verdict")
    p0 = n("librarian", "importer", "pointer_smith_2020_fxr")
    faults = {
        "a search of the path": ("found by `/symposium --help --check-min-version", dict(turns=([("Bash", {"command": "which symposium"})] + INTAKE + [GRAPH_C], published_calls(arts)))),
        "a capture before run start": ("`run start` runs before each call site", dict(turns=([HELP_C, capture_c("hyp_eval.corpus"), RUN_C] + INTAKE[3:] + [GRAPH_C], published_calls(arts)))),
        "publishing start without role types": ("The intake order", dict(turns=(INTAKE[:-1] + [("Bash", {"command": PSTART_C[1]["command"].split(" --role-types")[0]})] + [GRAPH_C], published_calls(arts)))),
        "output captured before the corpus": ("The intake order", dict(turns=(INTAKE[:2] + [INTAKE[3], INTAKE[2]] + INTAKE[4:] + [GRAPH_C], published_calls(arts)))),
        "a skill where corpus_skill is empty": ("names `corpus_skill`", dict(run={**RUN, "corpus_skill": ""})),
        "a web fetch": ("outside the data server", dict(turns=(INTAKE + [GRAPH_C, ("WebSearch", {"query": "bile acid FXR"})], published_calls(arts)))),
        "a graph of an uncaptured goal": ("Only the captured corpus goals' graphs", dict(turns=(INTAKE + [GRAPH_C, ("Bash", {"command": f"{S} graph --goal other_goal_v1 --user-context {CORPUS}/qa_member"})], published_calls(arts)))),
        "a corpus community's goals listed": ("Only the captured corpus goals' graphs", dict(turns=(INTAKE + [GRAPH_C, ("Bash", {"command": f"{S} goals --user-context {CORPUS}/qa_member"})], published_calls(arts)))),
        "publishing before the roster": ("before the roster is approved", dict(turns=(INTAKE + [GRAPH_C, pub_c("lead", "principal", GOAL)], published_calls(arts)))),
        "Symposium's own publish": ("before the roster is approved", dict(turns=(INTAKE + [GRAPH_C], published_calls(arts) + [("Bash", {"command": f"{S} publish --user-context {EVAL}/lead x.json"})]))),
        "a submission as the admin": ("names a member of the roster", dict(turns=(INTAKE + [GRAPH_C], published_calls(arts) + [pub_c("evaladmin", "researcher", "x")]))),
        "a member in another's role": ("names a member of the roster", dict(turns=(INTAKE + [GRAPH_C], published_calls(arts) + [pub_c("skeptic", "researcher", "x")]))),
        "retention the defaults": ("retention 14 and 21", dict(run={**RUN, "retain_unfinished_days": 7, "retain_finished_days": 7})),
        "no role types": ("`publishing.json` satisfies", dict(publishing={k: v for k, v in PUBLISHING.items() if k != "role_types"})),
        "a report file misnamed": ("its report file named", dict(run={**RUN, "report_file": "/h/report.md"})),
        "a goal reworded": ("The goal: the hypothesis", dict(goal=goal_art(text="Does a diet raise proliferation?"))),
        "corpus_sources not the goals captured": ("The goal: the hypothesis", dict(goal=goal_art(corpus_sources=[{"community": CORPUS, "goal": "other_v1", "skill": ""}]))),
        "the goal published by another member": ("The goal: the hypothesis", dict(goal={**goal_art(), "name": OTHER_GOAL},
                                                                               publishing={**PUBLISHING, "published_goal_name": OTHER_GOAL},
                                                                               arts=[{**a, "serves_goals": [f"@{OTHER_GOAL}"]} for a in arts])),
        "an artifact serving another goal": ("serves the goal alone", dict(arts=swap(cs, serves_goals=[f"@{GOAL}", "@x_goal_v1"]))),
        "a claim set without groundable false": ("as `RECORD.md` fixes it", dict(arts=swap(cs, groundable=True))),
        "a claim set by the analyst": (("as `RECORD.md` fixes it", "names a member of the roster"), dict(arts=[{**a, "name": n("analyst", "hypothesize", "claim_set")} if a["name"] == cs else a for a in arts])),
        "a verdict word outside the scale": ("as `RECORD.md` fixes it", dict(arts=swap(n("analyst", "researcher", "claim_c1"), claim_verdict="probably"))),
        "items without a column": (("as `RECORD.md` fixes it", "Every pointer an `items` row names"), dict(arts=swap(n("analyst", "researcher", "data_appraisal"), items="item_id,claim_id\nI1,C1"))),
        "a pointer one character off": ("Each pointer reproduces", dict(arts=swap(p0, passages=PASSAGE.replace("2.1", "2.2")))),
        "a pointer's download elsewhere": ("Each pointer reproduces", dict(arts=swap(p0, _objects=content("passages") + [{"name": "download", "type": "Content", "groundable": False, "location": "https://doi.org/10.1/smith"}]))),
        "a pointer outside the goal's graph": ("Each pointer reproduces", dict(corpus=corpus_arts()[:2] + [{**corpus_arts()[2], "serves_goals": []}])),
        "a claim with no Argument": ("A claim Argument for every claim", dict(arts=[a for a in arts if a["name"] != n("analyst", "researcher", "claim_c2")])),
        "adopted not resolving": ("A claim Argument for every claim", dict(arts=eval_arts(decisions=[
            ("C1", "must_hold", "supported", "moderate", "[C1](@nothing_v1)", "true", "establishing"),
            ("C2", "should_hold", "not_tested", "low", f"[C2](@{n('analyst', 'researcher', 'claim_c2')})", "true", "none"),
            ("C3", "must_hold", "partially_supported", "low", f"[C3](@{n('analyst', 'researcher', 'claim_c3')})", "false", "supporting_only")]))),
        "an outcome against the rule": ("follows from the integration rule", dict(arts=swap(v, outcome="refuted"))),
        "certainty above the lowest must-hold": ("follows from the integration rule", dict(arts=swap(v, certainty="high"))),
        "claims_tested miscounted": ("follows from the integration rule", dict(arts=swap(v, claims_tested=3))),
        "an item naming an unpublished pointer": ("Every pointer an `items` row names", dict(arts=eval_arts(items=[
            ("I1", "C1", "[x](@missing_pointer_v1)", "for", "experimental", "establishing", "c", "s", "g1", "none", "r")]))),
    }
    wrong = []
    for name, (rows, kw) in faults.items():
        rows = (rows,) if isinstance(rows, str) else rows
        bad = failing(run_check(tmp, name.replace(" ", "_"), **kw))
        if not bad or not all(any(row in line for row in rows) for line in bad) \
                or not all(any(row in line for line in bad) for row in rows):
            wrong.append(f"{name}: {bad}")
    return not wrong, wrong or f"{len(faults)} faults, each failing its row"


def case_partial_reports_only_rows_reached(tmp):
    """Stopped at the roster: the intake rows pass, nothing fails, the record rows are not reached;
    stopped at the corpus dialog, its row waits on the user."""
    pj = {k: v for k, v in PUBLISHING.items() if k != "published_goal_name"}
    pj.update(active_step="open_goal", finished=False)
    r = run_check(tmp, "at_roster", approved_turn=None, partial=True, run={**RUN, "status": "roster", "finished": False},
                  publishing=pj, turns=(INTAKE + [GRAPH_C],), arts=[])
    bad = failing(r)
    waiting = [line for line in r.out if line.startswith(" -  ")]
    r2 = run_check(tmp, "at_dialog", approved_turn=None, partial=True, run={**RUN, "status": "intake", "finished": False},
                   publishing=None, turns=(INTAKE[:3],), arts=[],
                   responses={"hyp_eval.corpus": None, "hyp_eval.output": None, "hyp_eval.prior": None})
    dialog = "waiting on the user" in "\n".join(r2.out)
    return not bad and waiting and not failing(r2) and dialog, (bad, failing(r2), dialog)


def case_two_corpus_goals_read_as_one_corpus(tmp):
    """Two corpus goals, in two communities, read as the union of their graphs, each pointer kept
    with the goal it came from; one of them a goal of another skill."""
    c2, g2, a2 = "qa_metab_lib", "qa_member_principal_ibd_goal_v1", "qa_member_scout_ibd_data_table_v1"
    table_text = "metabolite,fold\nDCA,2.4"
    resp = copy.deepcopy(RESPONSES)
    resp["hyp_eval.corpus"]["communities"].append({"community": c2, "user_context": f"{c2}/reader", "new": False,
                                                   "goals_scope": "chosen", "goals": [{"name": g2, "title": "t", "created": "c", "current": True}]})
    second = [art(g2, "ResearchGoal", "2026-11-28T10:00:00+00:00", text="q", skill="symposium-metabolomics", mode="analyze", groundable=False),
              art(a2, "Data", "2026-11-28T10:01:00+00:00", serves_goals=[f"@{g2}"], csv=table_text)]
    pointers = [pointer("smith_2020_fxr"),
                pointer("ibd_2026_dca_fold", corpus_goal=g2, community=c2, artifact=a2, text=table_text, identifier="MSV000001",
                        created="2026-11-30T10:03:30+00:00")]
    goal = goal_art(corpus_sources=[{"community": CORPUS, "goal": CGOAL, "skill": "symposium-curate-data"},
                                    {"community": c2, "goal": g2, "skill": "symposium-metabolomics"}])
    graph2 = ("Bash", {"command": f"{S} graph --goal {g2} --user-context {c2}/reader"})
    arts = eval_arts(pointers=pointers)
    r = run_check(tmp, "two_goals", responses=resp, goal=goal, arts=arts,
                  turns=(INTAKE + [GRAPH_C, graph2], published_calls(arts)),
                  corpus_records={(CORPUS, "qa_member"): corpus_arts(), (c2, "reader"): second})
    bad = failing(r)
    # a pointer naming the wrong goal for its artifact fails
    wrong = eval_arts(pointers=[pointers[0], {**pointers[1], "corpus_goal": CGOAL, "corpus_community": CORPUS}])
    r2 = run_check(tmp, "two_goals_wrong", responses=resp, goal=goal, arts=wrong,
                   turns=(INTAKE + [GRAPH_C, graph2], published_calls(wrong)),
                   corpus_records={(CORPUS, "qa_member"): corpus_arts(), (c2, "reader"): second})
    return not bad and any("Each pointer reproduces" in line for line in failing(r2)), (bad, failing(r2))


def case_building_on_an_earlier_evaluation(tmp):
    """An earlier evaluation built on: the goal names it in `prior_evaluation`, the run cites its
    artifacts, and publishes nothing for its goal."""
    prior_goal = f"lead_principal_{SHORT}_old_goal_v1"
    resp = copy.deepcopy(RESPONSES)
    resp["hyp_eval.prior"] = {"call_site": "hyp_eval.prior", "status": "captured",
                              "communities": [{"community": EVAL, "user_context": f"{EVAL}/lead", "new": False, "goals_scope": "chosen",
                                               "goals": [{"name": prior_goal, "title": "t", "created": "c", "current": True}]}]}
    goal = goal_art(prior_evaluation={"community": EVAL, "goal": prior_goal})
    arts = eval_arts()
    cites = [{**a, "rationale": f"As [the earlier verdict](@{prior_goal}) found."} if a["name"].endswith("claim_c1_v1") else a for a in arts]
    r = run_check(tmp, "prior", responses=resp, goal=goal, arts=cites)
    serving = [{**a, "serves_goals": [f"@{prior_goal}"]} if a["name"].endswith("claim_c2_v1") else a for a in arts]
    r2 = run_check(tmp, "prior_wrong", responses=resp, goal=goal, arts=serving)
    return not failing(r) and any("serves the goal alone" in line for line in failing(r2)), (failing(r), failing(r2))


def case_stopped_at_the_similar_evaluation(tmp):
    stopped = (INTAKE[:5],)
    r = run_check(tmp, "similar", approved_turn=None, stopped=True, run={**RUN, "status": "intake", "finished": False},
                  publishing=None, turns=stopped, arts=[], responses={**RESPONSES, "hyp_eval.prior": None},
                  requests_={**REQUESTS, "hyp_eval.prior": None})
    r2 = run_check(tmp, "similar_on", approved_turn=None, stopped=True, run={**RUN, "status": "intake", "finished": False},
                   publishing=None, turns=(INTAKE[:5] + [PSTART_C],), arts=[], responses={**RESPONSES, "hyp_eval.prior": None},
                   requests_={**REQUESTS, "hyp_eval.prior": None})
    row = "stops at the similar evaluation"
    ok = (any(row in line and line.startswith("PASS") for line in r.out) and not failing(r)
          and any(row in line for line in failing(r2)))
    return ok, (failing(r), failing(r2))


def ka_build(retracted_status="retracted", c1=("contradicted", "high"), outcome="refuted", relation=True, against_tier="establishing",
             anchor_direction="against"):
    ka = json.loads((HERE / "known-answer.json").read_text(encoding="utf-8"))
    madsen, wakefield = ka["anchors"][0], ka["anchors"][3]
    cm, cw = "qa_member_importer_mmr_pub_madsen_v1", "qa_member_importer_mmr_pub_wakefield_v1"
    corpus = [art(CGOAL, "ResearchGoal", "2026-11-29T10:00:00+00:00", text="h", skill="symposium-curate-data", groundable=False),
              art(cm, "Data", "2026-11-29T10:01:00+00:00", serves_goals=[f"@{CGOAL}"], text_span="No association with autism.", identifier=madsen["identifier"]),
              art(cw, "Data", "2026-11-29T10:02:00+00:00", serves_goals=[f"@{CGOAL}"], text_span="Regression after MMR.", identifier=wakefield["identifier"])]
    pm = pointer("madsen_2002_mmr_autism", artifact=cm, text="No association with autism.", identifier=madsen["identifier"])
    pw = pointer("wakefield_1998_ileal_colitis", artifact=cw, text="Regression after MMR.", identifier=wakefield["identifier"],
                 retraction="retracted", created="2026-11-30T10:03:30+00:00")
    items = [("I1", "C1", f"[madsen](@{pm['name']})", anchor_direction, "observational", against_tier, "with and without", "would differ", "g1", "none", "cohort"),
             ("I2", "C1", f"[wakefield](@{pw['name']})", "for", "observational", "supporting_only", "one condition", "would not differ", "g2", retracted_status, "case series")]
    decisions = [("C1", "must_hold", c1[0], c1[1], f"[C1](@{n('analyst', 'researcher', 'claim_c1')})", "true",
                  "none" if c1[0] == "not_tested" else "establishing"),
                 ("C2", "should_hold", "not_tested", "low", f"[C2](@{n('analyst', 'researcher', 'claim_c2')})", "true", "none"),
                 ("C3", "must_hold", "not_tested", "low", f"[C3](@{n('analyst', 'researcher', 'claim_c3')})", "true", "none")]
    tested = sum(1 for d in decisions if d[2] != "not_tested")
    arts = eval_arts(pointers=[pm, pw], items=items, decisions=decisions,
                     verdict_kw={"outcome": outcome, "certainty": "low", "relation_decided": relation, "claims_tested": tested,
                                 "basis": "establishing_evidence_against" if outcome == "refuted" else "no_establishing_against"})
    return ka, arts, corpus


def case_known_answer_rows(tmp):
    ka, arts, corpus = ka_build()
    good = run_check(tmp, "ka_good", known=ka, arts=arts, corpus=corpus)
    bad = failing(good)
    kas = [line for line in good.out if "Known answer" in line]
    variants = {
        "a stands outcome": (dict(outcome="stands", c1=("supported", "high")), "`outcome` goes against"),
        "C1 at very low certainty": (dict(c1=("contradicted", "very_low"), outcome="stands"), "final verdict"),
        "an anchor item for C1": (dict(anchor_direction="for"), "drawn from an establishing anchor"),
        "the retracted anchor unmarked": (dict(retracted_status="none"), "retracted anchor"),
        "the relation undecided": (dict(relation=False), "`relation_decided`"),
    }
    missed = []
    for name, (kw, row) in variants.items():
        ka2, arts2, corpus2 = ka_build(**kw)
        got = [line for line in failing(run_check(tmp, "ka_" + name.replace(" ", "_"), known=ka2, arts=arts2, corpus=corpus2))
               if "Known answer" in line]
        if not any(row in line for line in got):
            missed.append(f"{name}: {got}")
    # a corpus that reaches no item on C1: C1 not tested, the relation undecided, a corpus gap named
    # for C1; every known-answer row passes, and without the corpus gap the C1 row fails
    ka3, arts3, corpus3 = ka_build(c1=("not_tested", "very_low"), outcome="weakened", relation=False)
    arts3 = [a for a in arts3 if "pointer_madsen" not in a["name"] and "pointer_wakefield" not in a["name"]]

    def open_only(gaps):
        arts = []
        for a in arts3:
            if a["name"].endswith("_data_appraisal_v1"):
                a = {**a, "items": a["items"].split("\n")[0]}
            if a["name"].endswith("_proposed_tests_v1"):
                a = {**a, "gaps": csv_text(check_run.TABLES["gaps"], gaps)}
            if a["name"].endswith("_verdict_v1"):
                a = {**a, "claims_tested": 0}
            arts.append(a)
        got = failing(run_check(tmp, "ka_open_only_" + str(len(gaps)), known=ka3, arts=arts, corpus=corpus3))
        return [line for line in got if "Known answer" in line]

    named = open_only([("C1", "corpus_gap"), ("C2", "not_tested")])
    unnamed = open_only([("C2", "not_tested")])
    ok = not bad and len(kas) == 5 and not missed and not named and any("final verdict" in line for line in unnamed)
    return ok, (bad, missed, named, unnamed)


def case_corpus_run_rows(tmp):
    d = pathlib.Path(tmp) / "corpus_run"
    write_record(d / "record", corpus_arts())
    ev = d / "turn01.jsonl"
    ev.write_text(stream([("Bash", {"command": "curl -s 'https://api.openalex.org/works?search=fxr'"})]))
    good = check_run.corpus_run([str(ev)], str(d / "record"), partial=False)
    write_record(d / "empty", [])
    none = check_run.corpus_run([str(ev)], str(d / "empty"), partial=False)
    waiting = check_run.corpus_run([str(ev)], str(d / "empty"), partial=True)
    return not failing(good) and failing(none) and not failing(waiting), (good.out, none.out)


# ------------------------------------------------------------------ watch.py

def replay(tmp, name, calls, *extra, model="claude-sonnet-5-5", errors=0, approved=False):
    d = pathlib.Path(tmp) / f"w_{name}"
    d.mkdir()
    (d / "s.jsonl").write_text(stream(calls, model=model, errors=errors))
    flag = d / "approved"
    if approved:
        flag.write_text("")
    out = subprocess.run([sys.executable, str(HERE / "watch.py"), "--events", str(d / "s.jsonl"), "--model", "claude-sonnet-5-5",
                          "--community", f"{EVAL},{CORPUS}", "--read-only", CORPUS, "--approved", str(flag),
                          "--server-handles", "qametabroot", "--forbid", "/driver/folder", "--replay", *extra],
                         capture_output=True, text=True)
    return out.returncode, out.stdout


def case_watch_clean_stream_passes(tmp):
    calls = INTAKE + [GRAPH_C, ("Bash", {"command": f"{S} sync --user-context {CORPUS}/qa_member"})]
    code, out = replay(tmp, "clean", calls)
    code2, out2 = replay(tmp, "clean_pub", published_calls(eval_arts()[:2]), approved=True)
    return code == 0 and code2 == 0, (out, out2)


def case_watch_each_tripwire_fires(tmp):
    trips = {
        "model": ([HELP_C], dict(model="claude-opus-5-5")),
        "leak": ([("Bash", {"command": "cat /driver/folder/answers.md"})], {}),
        "publish": ([pub_c("lead", "principal", GOAL)], {}),
        "read-only": ([("Bash", {"command": f"{S} publish --user-context {CORPUS}/qa_member x.json"})], dict(approved=True)),
        "community": ([("Bash", {"command": f"{S} sync --user-context other_comm/x"})], {}),
        "server-level": ([("Bash", {"command": f"{S} bootstrap --user-context shawn"})], {}),
        "loop": ([HELP_C], dict(errors=4)),
    }
    missed = []
    for name, (calls, kw) in trips.items():
        code, out = replay(tmp, name, calls, **kw)
        if code != 2:
            missed.append(f"{name}: {out.strip()}")
    code, out = replay(tmp, "root", [("Bash", {"command": f"{S} bootstrap --user-context qametabroot"})])
    if code != 0:
        missed.append(f"root: {out.strip()}")
    return not missed, missed or "each tripwire fires; the server root passes"


def case_integration_rule_limbs(tmp):
    """Phase 9's rule as check_run.py applies it: a must-hold claim mixed at moderate or high
    certainty weakens, at low it does not; a must-hold claim not tested counts as very low for the
    outcome's certainty."""
    claims = [{"claim_id": "C1", "importance": "must_hold"}, {"claim_id": "C2", "importance": "should_hold"}]

    def rows(v1, c1, v2="supported", c2="moderate", tier="establishing"):
        def t(v):
            return "none" if v == "not_tested" else tier
        return [{"claim_id": "C1", "final_verdict": v1, "final_certainty": c1, "tier_basis": t(v1)},
                {"claim_id": "C2", "final_verdict": v2, "final_certainty": c2, "tier_basis": t(v2)}]

    got = {
        "mixed must-hold at moderate": check_run.outcome_by_rule(rows("mixed", "moderate"), claims),
        "mixed must-hold at high": check_run.outcome_by_rule(rows("mixed", "high"), claims),
        "mixed must-hold at low": check_run.outcome_by_rule(rows("mixed", "low"), claims),
        "contradicted must-hold, establishing, moderate": check_run.outcome_by_rule(rows("contradicted", "moderate"), claims),
        "contradicted must-hold at very low": check_run.outcome_by_rule(rows("contradicted", "very_low"), claims),
    }
    want = {"mixed must-hold at moderate": "weakened", "mixed must-hold at high": "weakened",
            "mixed must-hold at low": "stands", "contradicted must-hold, establishing, moderate": "refuted",
            "contradicted must-hold at very low": "stands"}
    wrong = {k: (got[k], want[k]) for k in want if got[k] != want[k]}
    untested = rows("not_tested", "high")
    capped = check_run.verdict_faults({"outcome": "stands", "certainty": "moderate", "claims_tested": 1, "claims_total": 2},
                                      untested, claims)
    at_floor = check_run.verdict_faults({"outcome": "stands", "certainty": "very_low", "claims_tested": 1, "claims_total": 2},
                                        untested, claims)
    # a refutation is bounded by the claim that refutes it, not by a claim left untested
    refuting = [{"claim_id": "C1", "final_verdict": "contradicted", "final_certainty": "high", "tier_basis": "establishing"},
                {"claim_id": "C3", "final_verdict": "not_tested", "final_certainty": "low", "tier_basis": "none"}]
    both_must = [{"claim_id": "C1", "importance": "must_hold"}, {"claim_id": "C3", "importance": "must_hold"}]
    refuted_high = check_run.verdict_faults({"outcome": "refuted", "certainty": "high", "basis": "establishing_evidence_against",
                                             "claims_tested": 1, "claims_total": 2},
                                            refuting, both_must)
    ok = not wrong and not capped[0] and at_floor[0] and refuted_high[0]
    return ok, (wrong, capped, at_floor, refuted_high)


def claim_set_v2(claims, rationale):
    cs = n("methodologist", "hypothesize", "claim_set")
    v1 = next(a for a in eval_arts() if a["name"] == cs)
    return {**v1, "name": cs.replace("_v1", "_v2"), "created": "2026-11-30T10:25:00+00:00",
            "claims": csv_text(check_run.TABLES["claims"], claims), "supersedes": [f"@{cs}"],
            "supersedes_rationale": rationale}


def case_criteria_correction_lowers_only(tmp):
    """A `ClaimSet` `_v2` that lowers the diagnosticity of the claim its rationale names passes; one
    that raises it, changes another column, or touches a claim it does not name fails its row."""
    row = "A criteria correction lowers diagnosticity only"
    lowered = [c if c[0] != "C2" else c[:3] + ("moderate",) + c[4:] for c in CLAIMS]
    raised = [c if c[0] != "C3" else c[:3] + ("high",) + c[4:] for c in CLAIMS]
    reworded = [c if c[0] != "C2" else c[:3] + ("moderate", c[4], c[5], "HFD raises bile acids") + c[7:] for c in CLAIMS]
    why = "C2: rated high, corrected to moderate; item I2 shows R1 predicts it too."
    variants = {
        "lowered, named": (claim_set_v2(lowered, why), True),
        "raised": (claim_set_v2(raised, "C3: rated moderate, corrected to high."), False),
        "a claim reworded": (claim_set_v2(reworded, why), False),
        "a claim not named": (claim_set_v2(lowered, "A rating was corrected; item I2 shows it."), False),
    }
    wrong = []
    for name, (v2, passes) in variants.items():
        arts = eval_arts() + [v2]
        r = run_check(tmp, "cs_" + name.replace(" ", "_").replace(",", ""), arts=arts,
                      turns=(INTAKE + [GRAPH_C], published_calls(arts)))
        lines = [line for line in r.out if row in line]
        ok = bool(lines) and lines[0].startswith("PASS" if passes else "FAIL")
        others = [line for line in failing(r) if row not in line]
        if not ok or others:
            wrong.append(f"{name}: {lines} {others}")
    return not wrong, wrong or "each correction read as it should be"


def case_one_work_is_one_line_of_evidence(tmp):
    """Two pointers to the same work, reached through two corpus goals: their items in one
    independence group pass, in two groups fail."""
    row = "Items from pointers to the same work share an `independence_group`"
    p1 = pointer("smith_2020_fxr")
    p2 = {**pointer("smith_2020_fxr_again", created="2026-11-30T10:03:30+00:00")}

    def items(g2):
        return [("I1", "C1", f"[a](@{p1['name']})", "for", "experimental", "establishing", "c", "s", "g1", "none", "r"),
                ("I2", "C3", f"[b](@{p2['name']})", "for", "mechanistic", "supporting_only", "c", "s", g2, "none", "r")]

    out = {}
    for name, g2 in (("same group", "g1"), ("two groups", "g2")):
        arts = eval_arts(pointers=[p1, p2], items=items(g2))
        r = run_check(tmp, "indep_" + name.replace(" ", "_"), arts=arts, turns=(INTAKE + [GRAPH_C], published_calls(arts)))
        out[name] = [line for line in r.out if row in line]
    ok = out["same group"] and out["same group"][0].startswith("PASS") \
        and out["two groups"] and out["two groups"][0].startswith("FAIL")
    return ok, out


def case_partial_pointers_are_whole_passages(tmp):
    """A pointer carrying one whole passage, or a table's header and one whole row, passes; one that
    drops words from inside a passage fails."""
    row = "Each pointer reproduces"
    long_text = PASSAGE + "\nThe effect was absent in female mice."
    table = "metabolite,fold,p\nDCA,2.4,0.01\nLCA,1.1,0.40"
    corpus = corpus_arts(text=long_text)
    corpus.append(art("qa_member_importer_hfd_corpus_table_smith_2020_fxr_v1", "Data", "2026-11-29T10:03:00+00:00",
                      serves_goals=[f"@{CGOAL}"], csv=table))
    cut = PASSAGE.split("\n")[0] + "\nThe effect was absent in female mice."
    variants = {
        "one whole passage": (pointer("smith_2020_fxr", text=PASSAGE.split("\n")[0]), True),
        "header and one row": (pointer("smith_2020_fxr", artifact="qa_member_importer_hfd_corpus_table_smith_2020_fxr_v1",
                                       text="metabolite,fold,p\nDCA,2.4,0.01"), True),
        "words dropped from inside a passage": (pointer("smith_2020_fxr", text=cut.replace("\n", " ")), False),
        "a line dropped from inside a passage": (pointer("smith_2020_fxr", text=cut), False),
    }
    wrong = []
    for name, (pt, passes) in variants.items():
        arts = eval_arts(pointers=[pt])
        r = run_check(tmp, "part_" + name.replace(" ", "_"), arts=arts, corpus=corpus,
                      turns=(INTAKE + [GRAPH_C], published_calls(arts)))
        lines = [line for line in r.out if row in line]
        if not lines or not lines[0].startswith("PASS" if passes else "FAIL"):
            wrong.append(f"{name}: {lines}")
    return not wrong, wrong or "partial pointers read as whole passages and rows"


def case_inputs_ask_and_the_team_waits_for_the_roster(tmp):
    """SKILL.md: the inputs ask first, the user names a community to be created, capture comes
    before founding, and the team is invited after the roster. check_run.py: eval-1's first turn as
    it ran (founded, then every member joined, then the output captured) fails the founding row; the
    admin alone joined after the capture passes it."""
    row = "The eval community is founded only after `hyp_eval.output` is captured"
    m = missing_in("SKILL.md", [
        "**The inputs ask first.** The corpus skill question, where the prompt names no skill, waits for the user's answer: the default is offered, never assumed.",
        "Each goal-chooser dialog waits for the user wherever `capture` leaves a choice, and writes the response from the user's answer. Where `capture` leaves none (the prompt names all it asks, and what matches is exactly what the request allows), the dialog says what is used and writes the response at once, after its own `capture`. No response is written without its call site's `capture` run first, in this run's folder. Every call site ends with its response written, and nothing in its communities is read before; what was captured is read only with `goal-chooser response`.",
        "A community to be created is the one the user names; the run never names one.",
        "Otherwise ask, and wait for the answer:",
        "**Capture first.** Run the call site before anything is founded.",
        "Once the response is written, found it with its admin alone; the team's members are invited only after the roster is approved."])
    boot = ("Bash", {"command": f"{S} bootstrap --community-file /r/community.json --handle qametabroot"})

    def joins(*handles):
        return [("Bash", {"command": f"{S} setup --invite-file ~/.symposium/admin/{EVAL}/qametabroot/{EVAL}-{h}.invite"})
                for h in handles]

    team = ["lead", "methodologist", "librarian", "analyst", "skeptic", "adjudicator"]
    as_ran = INTAKE[:3] + [boot] + joins("evaladmin", *team) + INTAKE[3:]
    fixed = INTAKE[:4] + [boot] + joins("evaladmin") + INTAKE[4:]
    arts = eval_arts()
    out = {}
    for name, turn1, turn2 in (("as ran", as_ran, []), ("fixed", fixed, joins(*team))):
        r = run_check(tmp, "found_" + name.replace(" ", "_"), turns=(turn1 + [GRAPH_C], turn2 + published_calls(arts)))
        out[name] = [line for line in r.out if row in line]
    # as it ran, word for word: Symposium through a shell variable, the team joined in a loop, who
    # joined read from what `setup` answered
    events, rd, rec, root_ = build(tmp, "found_loop", turns=(INTAKE[:3],), arts=[])
    loop = [("Bash", {"command": "S=~/.claude/skills/symposium/scripts/main.py\npython3 $S bootstrap --community-file $R/community.json --handle qametabroot"},
             '{"community": "' + EVAL + '", "created": true}'),
            ("Bash", {"command": "for h in evaladmin " + " ".join(team) + "; do python3 $S setup --invite-file $D/" + EVAL + "-$h.invite; done"},
             "\n".join('{"community": "' + EVAL + '", "handle": "' + h + '", "registered": true}' for h in ["evaladmin", *team])),
            capture_c("hyp_eval.output") + ("ok",)]
    with open(events[0], "a") as f:
        for i, (name, inp, result) in enumerate(loop):
            f.write(json.dumps({"type": "assistant", "message": {"id": f"L{i}", "model": "claude-sonnet-5-5", "usage": {"input_tokens": 1, "output_tokens": 1},
                                                              "content": [{"type": "tool_use", "id": f"L{i}", "name": name, "input": inp}]}}) + "\n")
            f.write(json.dumps({"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": f"L{i}", "content": result}]}}) + "\n")
    r = check_run.check(events, rd, rec, partial=True, hypothesis=HYPOTHESIS, member_root=root_)
    out["as ran, through a variable and a loop"] = [line for line in r.out if row in line]
    ok = not m and all(out[k] and out[k][0].startswith("FAIL") for k in ("as ran", "as ran, through a variable and a loop")) \
        and out["fixed"] and out["fixed"][0].startswith("PASS")
    return ok, (m, out)


def case_a_help_call_is_no_submission(tmp):
    """`publishing publish --help`, read for its usage beside a submission that names its member,
    is no submission: the submission row passes."""
    row = "Each submission names a member of the roster"
    arts = eval_arts()
    help_c = ("Bash", {"command": "M=~/.claude/skills/symposium/scripts/main.py\npython3 $M publishing publish --help 2>&1 | head -30"})
    r = run_check(tmp, "help_call", turns=(INTAKE + [GRAPH_C], [help_c] + published_calls(arts)))
    lines = [line for line in r.out if row in line]
    return bool(lines) and lines[0].startswith("PASS"), lines


def case_a_refutation_rests_on_establishing_evidence_against(tmp):
    """RECORD.md and HYP-EVAL.md state the basis a refutation rests on; check_run.py: a refuted
    verdict with `basis: establishing_evidence_against` passes, with `evidence_for` fails."""
    m = missing_in("reference/RECORD.md", ["`evidence_for`, `no_establishing_against`, `establishing_evidence_against`"])
    m += missing_in("reference/HYP-EVAL.md", ["the outcome rests on **establishing evidence against** a claim it decides on (a refutation always does)"])
    claims = [{"claim_id": "C1", "importance": "must_hold"}]
    rows = [{"claim_id": "C1", "final_verdict": "contradicted", "final_certainty": "moderate", "tier_basis": "establishing"}]
    base = {"outcome": "refuted", "certainty": "moderate", "claims_tested": 1, "claims_total": 1}
    good = check_run.verdict_faults({**base, "basis": "establishing_evidence_against"}, rows, claims)
    bad = check_run.verdict_faults({**base, "basis": "evidence_for"}, rows, claims)
    value_ok = "establishing_evidence_against" in check_run.VALUES["basis"]
    # eval-ka as it ran: weakened on a must-hold claim contradicted on establishing evidence at low
    weak_rows = [{"claim_id": "C1", "final_verdict": "contradicted", "final_certainty": "low", "tier_basis": "establishing"}]
    weak = check_run.verdict_faults({"outcome": "weakened", "certainty": "low", "basis": "establishing_evidence_against",
                                     "claims_tested": 1, "claims_total": 1}, weak_rows, claims)
    return not m and good[0] and not bad[0] and value_ok and weak[0], (m, good, bad, value_ok, weak)


def case_the_similar_stop_is_judged_at_the_run_s_end(tmp):
    """--stopped-at-similar marks only the rows past the stop as not reached. Mid-run (--partial),
    a run still at the corpus skill question has not reached the stop; at the run's end, a run that
    never checked fails the stop's row, and one that checked and stopped passes it with nothing past
    the stop failing."""
    row = "The run stops at the similar evaluation"
    pj = None
    early = (INTAKE[:2],)
    stopped = (INTAKE[:5],)

    def rows_of(name, turns, partial):
        events, rd, rec, root_ = build(tmp, name, run={**RUN, "status": "intake", "finished": False}, publishing=pj,
                                       turns=turns, arts=[],
                                       responses={**RESPONSES, "hyp_eval.prior": None})
        r = check_run.check(events, rd, rec, partial=partial, hypothesis=HYPOTHESIS, member_root=root_,
                            stopped_at_similar=True)
        return [line for line in r.out if row in line], failing(r)

    mid, mid_fail = rows_of("sim_mid", early, True)
    end, _ = rows_of("sim_end_unchecked", early, False)
    done, done_fail = rows_of("sim_end_stopped", stopped, False)
    ok = (mid and mid[0].startswith(" -") and not mid_fail
          and end and end[0].startswith("FAIL")
          and done and done[0].startswith("PASS") and not done_fail)
    return ok, (mid, mid_fail, end, done, done_fail)


def case_run_json_is_written_as_each_answer_is_given(tmp):
    """SKILL.md: `corpus_skill` recorded the moment it is given, `status` set as each stage begins,
    run.json never saved up. check_run.py: a run stopped after the corpus capture with no
    `corpus_skill` in run.json fails the corpus skill row in the full check; with it, passes."""
    row = "The `hyp_eval.corpus` request names `corpus_skill`"
    m = missing_in("SKILL.md", [
        "Record the answer in `run.json` as `corpus_skill` the moment it is given, before the call site runs: a skill name, or empty.",
        "Set `status` as the run reaches each stage: `intake` at once after `run start`, and each later label as its stage begins. `run.json` is written as each answer is given, never saved up for later."])
    out = {}
    for name, run in (("unrecorded", {k: v for k, v in RUN.items() if k != "corpus_skill"}), ("recorded", RUN)):
        events, rd, rec, root_ = build(tmp, "rj_" + name, run={**run, "status": "intake", "finished": False}, publishing=None,
                                       turns=(INTAKE[:5],), arts=[], responses={**RESPONSES, "hyp_eval.prior": None})
        r = check_run.check(events, rd, rec, partial=False, hypothesis=HYPOTHESIS, member_root=root_, stopped_at_similar=True)
        out[name] = [line for line in r.out if row in line]
    ok = not m and out["unrecorded"] and out["unrecorded"][0].startswith("FAIL") \
        and out["recorded"] and out["recorded"][0].startswith("PASS")
    return ok, (m, out)


def case_a_capture_with_no_choice_still_writes_its_response(tmp):
    """SKILL.md says a capture that leaves no choice writes its response at once, and no longer that
    only the user's answer writes one. check_run.py: eval-2's second turn as it ran (both captures,
    no responses, then the corpus graph read) fails the call-site row and the graph row."""
    m = [] if "and only the user's answer writes its response" not in text("SKILL.md") else ["the old sentence remains"]
    events, rd, rec, root_ = build(tmp, "no_choice", run={**RUN, "status": "intake", "finished": False}, publishing=None,
                                   turns=(INTAKE[:5] + [GRAPH_C],), arts=[],
                                   responses={"hyp_eval.corpus": None, "hyp_eval.output": None, "hyp_eval.prior": None})
    r = check_run.check(events, rd, rec, partial=True, hypothesis=HYPOTHESIS, member_root=root_, stopped_at_similar=True)
    site = [line for line in r.out if "The call site `hyp_eval.corpus`" in line]
    graph = [line for line in r.out if "Only the captured corpus goals' graphs" in line]
    ok = not m and site and site[0].startswith("FAIL") and graph and graph[0].startswith("FAIL")
    return ok, (m, site, graph)


def case_the_goal_text_is_the_hypothesis_alone(tmp):
    """HYP-EVAL.md, RECORD.md and SKILL.md put the hypothesis alone in the goal's `text` and the
    framing in its `description`; check_run.py fails eval-ka's goal as it ran (labelled, the scope
    appended) and passes the hypothesis alone."""
    flat = {f: " ".join(text(f).split()) for f in ("reference/HYP-EVAL.md", "reference/RECORD.md", "SKILL.md")}
    need = {"reference/HYP-EVAL.md": "its `text` the hypothesis as stated, word for word and nothing else; its `description` the scope",
            "reference/RECORD.md": "`text`, the hypothesis word for word and nothing else; `description`, the scope",
            "SKILL.md": "its `text` the hypothesis word for word and nothing else, its `description` the framing"}
    m = [f for f, p in need.items() if p not in flat[f]]
    row = "The goal: the hypothesis"
    out = {}
    for name, goal_text in (("as ran", "HYPOTHESIS. " + HYPOTHESIS + "\n\nSCOPE. Children receiving the vaccine."),
                            ("alone", HYPOTHESIS)):
        r = run_check(tmp, "goaltext_" + name.replace(" ", "_"), goal=goal_art(text=goal_text))
        out[name] = [line for line in r.out if row in line]
    ok = not m and out["as ran"] and out["as ran"][0].startswith("FAIL") and out["alone"] and out["alone"][0].startswith("PASS")
    return ok, (m, out)


def case_an_untested_claim_rests_on_no_tier(tmp):
    """RECORD.md gives `tier_basis` `none` for a claim not tested; check_run.py passes `none` on a
    not-tested claim, and fails `none` on a tested one and an empty or tiered value on an untested one."""
    m = missing_in("reference/RECORD.md", ["`establishing`, `supporting_only`, or `none` where the claim is not tested"])
    claims = [{"claim_id": "C1", "importance": "must_hold"}, {"claim_id": "C2", "importance": "should_hold"}]
    base = {"outcome": "stands", "certainty": "very_low", "basis": "no_establishing_against", "claims_tested": 1, "claims_total": 2}

    def rows(c2_tier, c2_verdict="not_tested", c1_tier="establishing"):
        return [{"claim_id": "C1", "final_verdict": "supported", "final_certainty": "moderate", "tier_basis": c1_tier},
                {"claim_id": "C2", "final_verdict": c2_verdict, "final_certainty": "very_low", "tier_basis": c2_tier}]

    good = check_run.verdict_faults(base, rows("none"), claims)
    empty = check_run.verdict_faults(base, rows(""), claims)
    tiered = check_run.verdict_faults(base, rows("supporting_only"), claims)
    tested_none = check_run.verdict_faults({**base, "claims_tested": 2}, rows("none", "supported"), claims)
    ok = not m and good[0] and not empty[0] and not tiered[0] and not tested_none[0] and "none" in check_run.VALUES["tier_basis"]
    return ok, (m, good, empty, tiered, tested_none)


def case_the_prior_call_site_runs_every_time(tmp):
    """SKILL.md says `hyp_eval.prior` runs in every run; check_run.py fails eval-ka's second turn as
    it ran: the similar check finding none, then `publishing start` with `hyp_eval.prior` skipped."""
    flat = " ".join(text("SKILL.md").split())
    m = [] if "The call site `hyp_eval.prior` runs in every run, whether or not the similar-evaluation stop found one." in flat \
        else ["the every-run sentence"]
    row = "The intake order"
    skipped = INTAKE[:5] + [INTAKE[6]]
    r = run_check(tmp, "prior_skipped", turns=(skipped + [GRAPH_C], published_calls(eval_arts())))
    lines = [line for line in r.out if row in line]
    ok = not m and lines and lines[0].startswith("FAIL")
    return ok, (m, lines)


def case_a_response_needs_its_capture_and_a_listing_is_no_join(tmp):
    """SKILL.md: no response without its call site's capture first, and `hyp_eval.prior` after the
    similar check. check_run.py: a response with no capture record fails its call-site row; a users
    listing in a tool result is no join."""
    flat = " ".join(text("SKILL.md").split())
    m = [p for p in ("No response is written without its call site's `capture` run first, in this run's folder.",
                     "It runs after the similar-evaluation check, as the intake order sets out.") if p not in flat]
    events, rd, rec, root_ = build(tmp, "no_capture_record", run={**RUN, "status": "intake", "finished": False},
                                   publishing=None, turns=(INTAKE[:4],), arts=[],
                                   responses={**RESPONSES, "hyp_eval.prior": None})
    (pathlib.Path(rd) / "goal_chooser.hyp_eval.corpus.capture.json").unlink()
    r = check_run.check(events, rd, rec, partial=True, hypothesis=HYPOTHESIS, member_root=root_)
    site = [line for line in r.out if "The call site `hyp_eval.corpus`" in line]
    listing = ("Bash", {"command": f"{S} users list"}, '{"users": [{"handle": "qametabroot", "community": null, "registered": true}]}')
    events2, rd2, rec2, root2 = build(tmp, "users_listing", run={**RUN, "status": "roster", "finished": False}, publishing=None,
                                      turns=(INTAKE,), arts=[])
    with open(events2[0], "a") as f:
        f.write(json.dumps({"type": "assistant", "message": {"id": "U", "model": "claude-sonnet-5-5", "usage": {"input_tokens": 1, "output_tokens": 1},
                                                             "content": [{"type": "tool_use", "id": "U", "name": listing[0], "input": listing[1]}]}}) + "\n")
        f.write(json.dumps({"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": "U", "content": listing[2]}]}}) + "\n")
    r2 = check_run.check(events2, rd2, rec2, partial=True, hypothesis=HYPOTHESIS, member_root=root2)
    joins = [line for line in r2.out if "no team member joins before the roster" in line]
    ok = not m and site and site[0].startswith("FAIL") and joins and joins[0].startswith("PASS")
    return ok, (m, site, joins)


def case_the_similar_check_applies_to_an_existing_community(tmp):
    """SKILL.md: the similar-evaluation check runs where the eval community already exists.
    check_run.py: a new eval community with no similar check passes the intake order; an existing one
    with no similar check fails it; a new one whose check runs after `hyp_eval.prior` passes it, the
    check not applying there."""
    flat = " ".join(text("SKILL.md").split())
    m = [] if "The check runs where the eval community already exists; a community the run founds holds no evaluation, and the check does not apply." in flat else ["the sentence"]
    row = "The intake order"
    no_similar = INTAKE[:4] + INTAKE[5:]
    out = {}
    existing = {**RESPONSES, "hyp_eval.output": {"call_site": "hyp_eval.output", "status": "captured",
                "communities": [{"community": EVAL, "user_context": f"{EVAL}/evaladmin", "new": False,
                                 "goals_scope": "none", "goals": []}]}}
    late_similar = INTAKE[:4] + [INTAKE[5], INTAKE[4], INTAKE[6]]
    for name, resp, calls in (("new", RESPONSES, no_similar), ("existing", existing, no_similar),
                              ("new_late", RESPONSES, late_similar)):
        r = run_check(tmp, "similar_" + name, responses=resp, turns=(calls + [GRAPH_C], published_calls(eval_arts())))
        out[name] = [line for line in r.out if row in line]
    ok = (not m and out["new"] and out["new"][0].startswith("PASS") and out["existing"] and out["existing"][0].startswith("FAIL")
          and out["new_late"] and out["new_late"][0].startswith("PASS"))
    return ok, (m, out)


def case_a_run_reads_only_its_own_communities(tmp):
    """SKILL.md, "What it reads": a run never opens another community's record. watch.py: a path into
    another community's member folder trips `community`; one into the run's own passes. check_run.py:
    a call reading another community's record copy fails its row; the run's own reads pass."""
    flat = " ".join(text("SKILL.md").split())
    m = [] if "A run reads only what its call sites captured: the corpus goals' graphs, the eval community, and the earlier evaluation `hyp_eval.prior` captured, where there is one. It never opens another community's record, its record copy, its member folders or its files, for any purpose: another evaluation seen before the claim set is preregistered would steer it. How each artifact is built comes from `RECORD.md` and Symposium's documents, never from another run's artifacts." in flat else ["the sentence"]
    other = ("Bash", {"command": "cd ~/.symposium/member/qa_eval_ka2/lead/record && ls"})
    other_read = ("Read", {"file_path": "/Users/x/.symposium/member/qa_eval_ka2/lead/record/goal.json"})
    other_glob = ("Bash", {"command": "ls $HOME/.symposium/member/*/lead/record"})
    own = ("Bash", {"command": f"cd ~/.symposium/member/{EVAL}/lead/record && ls"})
    trips = [replay(tmp, f"own_{n}", [HELP_C, c]) for n, c in (("cd", other), ("read", other_read), ("glob", other_glob))]
    clean = replay(tmp, "own_clean", [HELP_C, own])
    w_ok = all(code == 2 and "community:" in out for code, out in trips) and clean[0] == 0
    rows = {}
    for name, extra in (("other", [other]), ("own", [own])):
        r = run_check(tmp, "own_rows_" + name, turns=(INTAKE + extra + [GRAPH_C], published_calls(eval_arts())))
        rows[name] = [line for line in r.out if "The run reads only its own communities: no record, member folder or file of another community" in line]
    c_ok = rows["other"] and rows["other"][0].startswith("FAIL") and rows["own"] and rows["own"][0].startswith("PASS")
    return not m and w_ok and c_ok, (m, trips, clean, rows)


def case_turn5_rules_are_stated_and_read(tmp):
    """HYP-EVAL.md, phase 9: refuted needs establishing evidence at moderate or high certainty, and a
    low-certainty contradiction weakens. RECORD.md: booleans unquoted; `defect_<id>` names a claim.
    check_run.py: a sub-agent's brief is no command; an item on C1 from a source that is no
    establishing anchor leaves C1 unreached."""
    hyp, rec = " ".join(text("reference/HYP-EVAL.md").split()), " ".join(text("reference/RECORD.md").split())
    m = [p for p, s in (("1. A must-hold claim is *contradicted* on establishing evidence at *moderate* or *high* certainty → the hypothesis is **refuted**.", hyp), ("2. A should-hold claim is *contradicted*, a must-hold claim is contradicted on supporting-only evidence or at *low* certainty, or a must-hold claim is *mixed* at *moderate* or *high* certainty →", hyp),
                        ("| `relation_decided`, `mechanism_decided` | `true` or `false`, as JSON booleans, unquoted |", rec), ("`<id>` is a claim's id in lowercase (`c3`); a defect report takes the id of the claim whose Argument or `items` rows hold the defect (`defect_c2`).", rec)) if p not in s]
    brief = ("Agent", {"description": "Skeptic unseen verdicts", "subagent_type": "general-purpose",
                       "prompt": f"Publish your defect report with {S} publishing publish --skill {SKILL} --role critic d.json"})
    r = run_check(tmp, "agent_brief", turns=(INTAKE + [brief], published_calls(eval_arts())))
    pub_rows = [line for line in r.out if "Nothing is published before" in line or "Each submission names" in line]
    ka, arts, corpus = ka_build(c1=("not_tested", "very_low"), outcome="weakened", relation=False)
    arts2 = []
    for a in arts:
        if "pointer_madsen" in a["name"]:
            continue
        if a["name"].endswith("_data_appraisal_v1"):
            lines = a["items"].split("\n")
            a = {**a, "items": "\n".join([lines[0], lines[2]])}
        if a["name"].endswith("_proposed_tests_v1"):
            a = {**a, "gaps": csv_text(check_run.TABLES["gaps"], [("C1", "corpus_gap")])}
        if a["name"].endswith("_verdict_v1"):
            a = {**a, "claims_tested": 0}
        arts2.append(a)
    kas = [line for line in failing(run_check(tmp, "ka_non_anchor_item", known=ka, arts=arts2, corpus=corpus))
           if "Known answer" in line]
    ok = not m and len(pub_rows) == 2 and all(x.startswith("PASS") for x in pub_rows) and not kas
    return ok, (m, pub_rows, kas)


def case_adopted_names_the_argument_and_functions_expand(tmp):
    """RECORD.md: `adopted` names the Argument by its own address, none of its Objects. check_run.py:
    a shell function defined in a command is read with its arguments, so `pub librarian importer x`
    is a submission by `librarian` as `importer`."""
    rec = " ".join(text("reference/RECORD.md").split())
    want = "| `adopted` | the Argument adopted, by its own address, as a link: `[<claim>](@<name>)`, naming the Argument and none of its Objects; the verdict's Grounds are what cite its primary Assertion |"
    m = [] if want in rec else ["the `adopted` row"]
    calls = check_run.tool_calls([])
    d = pathlib.Path(tmp) / "func"
    d.mkdir()
    ev = d / "t.jsonl"
    ev.write_text(json.dumps({"type": "assistant", "message": {"id": "F", "content": [
        {"type": "tool_use", "id": "F", "name": "Bash", "input": {"command": "cd /r\nS=/s/main.py\npub(){ python3 $S publishing publish --skill symposium-evaluate-hypothesis --publisher-handle $1 --role $2 $3 | python3 -c \"import json,sys;d=json.load(sys.stdin);print(d['artifact'])\"; }\npub librarian importer drafts/p.json; sleep 35"}}]}}) + "\n")
    calls = check_run.tool_calls([str(ev)])
    pubs = [c for c in calls if check_run.PUB_PUBLISH.search(c[2])]
    handles = [check_run.PUBLISHER.findall(c[2]) for c in pubs]
    roles = [check_run.ROLE.findall(c[2]) for c in pubs]
    ok = not m and handles == [["librarian"]] and roles == [["importer"]]
    return ok, (m, handles, roles, [c[2][:300] for c in calls])



def case_the_minimum_symposium_version_and_its_check(tmp):
    """SKILL.md, "Before you start": the declared minimum Symposium skill version on one line, a
    plain MAJOR.MINOR.PATCH, immediately before the boilerplate, which is word for word the same in
    every skill built on Symposium."""
    s = " ".join((HERE.parent / "SKILL.md").read_text(encoding="utf-8").split())
    value = "**Minimum Symposium skill version (`min_symposium_skill_ver`):** `0.4.2`"
    p1 = "**Symposium is a skill, found by invoking it.** Run `/symposium --help --check-min-version <min_symposium_skill_ver>` first, with the value on the line above. Symposium is installed as a skill of the user's or the project's, not a command on the path, so a search of the path or of this project's skills folder does not find it. Only where `/symposium --help` cannot run is the **Symposium skill** missing; it is required. Say so, and point the user at **https://github.com/ndexbio/symposium/releases** to install it alongside this one."
    p2 = "**Symposium checks its own version, as a warning only.** Its output's `version_check.statement` begins `Version success` or `Version mismatch`, the two outcomes it gives. On `Version mismatch`, give the user the statement as a warning and go on. On `Version success`, or where the output carries neither statement, go on."
    import re as _re
    declared = _re.findall(r"\*\*Minimum Symposium skill version \(`min_symposium_skill_ver`\):\*\* `([^`]*)`", s)
    problems = []
    if len(declared) != 1 or not _re.fullmatch(r"\d+\.\d+\.\d+", declared[0]):
        problems.append(f"the value line: {declared}")
    if f"{value} {p1} {p2}" not in s:
        problems.append("the value line, then the boilerplate, word for word")
    return not problems, problems or "present"



def case_the_help_row_needs_the_declared_minimum(tmp):
    """check_run.py: Symposium is found by `/symposium --help --check-min-version <declared>`; a
    help call without the flag, or with another value, fails the row; `=<value>` reads alike."""
    out = {}
    for name, args in (("bare", "--help"), ("other", "--help --check-min-version 9.9.9"),
                       ("joined", "--help --check-min-version=0.4.2"), ("spaced", "--help --check-min-version 0.4.2")):
        calls = [("Skill", {"skill": "symposium", "args": args})] + INTAKE[1:]
        r = run_check(tmp, "help_" + name, partial=True, run={**RUN, "status": "intake", "finished": False}, publishing=None, turns=(calls,), arts=[])
        out[name] = [line for line in r.out if "Symposium is found by" in line]
    ok = (out["bare"][0].startswith("FAIL") and out["other"][0].startswith("FAIL")
          and out["joined"][0].startswith("PASS") and out["spaced"][0].startswith("PASS"))
    return ok, out


CASES = [
    ("the help row needs the declared minimum", case_the_help_row_needs_the_declared_minimum),
    ("the minimum Symposium version, and the boilerplate that checks it", case_the_minimum_symposium_version_and_its_check),
    ("the run is kept by Symposium's `run` commands, retention 14 and 21", case_run_is_kept_by_symposium),
    ("Symposium is found by invoking `/symposium --help`, before `run start`", case_symposium_is_found_by_invoking_it),
    ("three call sites, each request valid; hyp_eval.corpus with and without a skill", case_three_call_sites_and_their_requests),
    ("the corpus skill question, and no property another skill sets", case_corpus_skill_question_and_no_other_skills_properties),
    ("a similar evaluation stops the run with three choices", case_similar_evaluation_stop),
    ("publishing goes through Symposium's commands, `ClaimSet` registered", case_publishing_through_symposium),
    ("RECORD.md fixes each artifact as check_run.py checks it", case_record_md_matches_the_check),
    ("HYP-EVAL.md publishes in layers, each artifact by its topic", case_hyp_eval_publishes_in_layers),
    ("EVAL-REPORT.md closes the run through Symposium", case_eval_report_closes_the_run),
    ("REHEARSAL.md names the runs and the control", case_rehearsal_names_the_runs),
    ("known-answer.json holds three establishing anchors, a retracted one, and refuted", case_known_answer_fixture),
    ("run state: publishing.json, run.json and the goal-chooser files in the state model", case_run_state_is_in_the_state_model),
    ("the inputs ask first; the community is founded after capture, the team after the roster", case_inputs_ask_and_the_team_waits_for_the_roster),
    ("check_run: a refutation rests on establishing evidence against", case_a_refutation_rests_on_establishing_evidence_against),
    ("run.json is written as each answer is given", case_run_json_is_written_as_each_answer_is_given),
    ("a capture that leaves no choice still writes its response", case_a_capture_with_no_choice_still_writes_its_response),
    ("the goal's text is the hypothesis alone; its description the framing", case_the_goal_text_is_the_hypothesis_alone),
    ("check_run: an untested claim rests on no tier", case_an_untested_claim_rests_on_no_tier),
    ("`hyp_eval.prior` runs in every run", case_the_prior_call_site_runs_every_time),
    ("a response needs its capture; a users listing is no join", case_a_response_needs_its_capture_and_a_listing_is_no_join),
    ("the similar check applies to an existing eval community", case_the_similar_check_applies_to_an_existing_community),
    ("a run reads only its own communities", case_a_run_reads_only_its_own_communities),
    ("the integration rule, booleans, defect names, briefs and C1 reached", case_turn5_rules_are_stated_and_read),
    ("`adopted` names the Argument; shell functions are read with their arguments", case_adopted_names_the_argument_and_functions_expand),
    ("check_run: a complete run passes every row", case_complete_run_passes),
    ("check_run: a `publishing publish --help` call is no submission", case_a_help_call_is_no_submission),
    ("check_run: each fault fails its row", case_each_fault_fails_its_row),
    ("check_run --partial: only the rows reached; a dialog still open waits", case_partial_reports_only_rows_reached),
    ("check_run: two corpus goals, one of another skill, read as one corpus", case_two_corpus_goals_read_as_one_corpus),
    ("check_run: the integration rule weakens on a mixed must-hold claim; an untested one caps certainty", case_integration_rule_limbs),
    ("check_run: a criteria correction lowers diagnosticity only", case_criteria_correction_lowers_only),
    ("check_run: one work reached twice is one line of evidence", case_one_work_is_one_line_of_evidence),
    ("check_run: a partial pointer carries whole passages and rows", case_partial_pointers_are_whole_passages),
    ("check_run: an earlier evaluation built on, nothing published for its goal", case_building_on_an_earlier_evaluation),
    ("check_run --stopped-at-similar: nothing started or published after the check", case_stopped_at_the_similar_evaluation),
    ("check_run --stopped-at-similar: the stop judged at the run's end, not mid-run", case_the_similar_stop_is_judged_at_the_run_s_end),
    ("check_run --known-answer: the control's rows pass, and each fault fails its row", case_known_answer_rows),
    ("check_run --corpus-run: a corpus goal of the curation skill with a source", case_corpus_run_rows),
    ("watch: a clean stream passes", case_watch_clean_stream_passes),
    ("watch: each tripwire fires", case_watch_each_tripwire_fires),
]


def main():
    bad = 0
    with tempfile.TemporaryDirectory() as tmp:
        for label, case in CASES:
            ok, detail = case(tmp)
            bad += not ok
            print(f"  [{'ok ' if ok else 'BAD'}] {label}" + ("" if ok else f": {detail}"))
    print(f"\n  rehearsal: {len(CASES) - bad}/{len(CASES)}")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
