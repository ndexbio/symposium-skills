"""drive.sh and deploy.sh end to end, with a stand-in for the session and for Symposium.

    python3 test_drive.py

A stub `claude` writes a recorded event stream and the run's folder a session would leave; a stub
Symposium logs the commands it is given, and a sync brings a community's accepted artifacts into
the member's record copy. Each case runs drive.sh under a temporary home and checks what it leaves:
the turn's files, the run folder copied, every member's record synced, the approval turn recorded,
what reaches check_run.py, and its exit code (0 when the rows reached pass, 4 when one fails or the
watcher stops the session, 5 when a sync fails). The event streams, run folders and records are
built with evaluate-hypothesis's own test fixtures. Standard library only; exits 0 when every case
passes.
"""

import hashlib
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import time

HERE = pathlib.Path(__file__).resolve().parent
SKILL_REPO = pathlib.Path(os.environ.get("SKILL_REPO", HERE.parents[1]))
CORPUS_SKILL_REPO = pathlib.Path(os.environ.get("CORPUS_SKILL_REPO", HERE.parents[2] / "symposium-curate-data"))
SYMPOSIUM_SKILL = os.environ.get("SYMPOSIUM_SKILL", str(pathlib.Path.home() / ".claude/skills/symposium"))
sys.path.insert(0, str(SKILL_REPO / "rehearsal"))
import test_rehearsal as fx  # noqa: E402

STUB_CLAUDE = """#!/bin/sh
# stands in for a session: the turn's recorded stream, and the run folder it leaves under the
# skill's home ($STUB_RUNS); it logs the arguments it was given
echo "$@" >> "$STUB_DIR/claude.args"
cat "$STUB_DIR/stream$STUB_TURN.jsonl"
mkdir -p "$HOME/$STUB_RUNS/runs/x_20261130T100000Z"
cp "$STUB_DIR"/run$STUB_TURN/* "$HOME/$STUB_RUNS/runs/x_20261130T100000Z/" 2>/dev/null || true
# a held session (STUB_HOLD seconds): the turn's result, then a background gate keeps it open;
# a working session (STUB_KEEP seconds): the result, then it goes on writing
if [ -n "${STUB_HOLD:-}" ]; then
  echo '{"type":"result","subtype":"success","num_turns":3,"result":"done"}'
  "$STUB_DIR/fakegate" --watch --user-context c/h &
  echo $! > "$STUB_DIR/gate.pid"
  sleep "$STUB_HOLD"
fi
if [ -n "${STUB_KEEP:-}" ]; then
  echo '{"type":"result","subtype":"success","num_turns":3,"result":"first"}'
  i=0; while [ $i -lt "$STUB_KEEP" ]; do sleep 1; echo '{"type":"system","subtype":"keep"}'; i=$((i + 1)); done
  echo '{"type":"system","subtype":"last"}'
fi
"""
STUB_SYMPOSIUM = """#!/bin/sh
# stands in for Symposium: logs each command; a sync brings the community's accepted artifacts
# into that member's record copy
echo "$@" >> "$STUB_DIR/symposium.log"
[ -f "$STUB_DIR/sync-fails" ] && [ "$1" = sync ] && exit 1
if [ "$1" = sync ]; then
  ctx=$3; c=${ctx%%/*}; h=${ctx#*/}
  cp "$STUB_DIR/record-$c"/*.json "$HOME/.symposium/member/$c/$h/record/" 2>/dev/null || true
fi
"""
EVAL, CORPUS = fx.EVAL, fx.CORPUS
COMMUNITIES = f"{EVAL},{CORPUS}"


def setup(tmp, turns, rundirs, members=(), eval_arts=(), corpus_arts=(), runs_home=".symposium-evaluate-hypothesis"):
    t = pathlib.Path(tmp)
    home, stub, qa, driver = t / "home", t / "stub", t / "qa", t / "driver"
    for d in (home, stub / "bin", qa, driver):
        d.mkdir(parents=True)
    shutil.copy(HERE / "drive.sh", driver / "drive.sh")
    (driver / "hypothesis.txt").write_text(fx.HYPOTHESIS + "\n")
    (stub / "bin" / "claude").write_text(STUB_CLAUDE)
    (stub / "symposium").write_text(STUB_SYMPOSIUM)
    for p in (stub / "bin" / "claude", stub / "symposium"):
        p.chmod(0o755)
    for i, calls in enumerate(turns, 1):
        (stub / f"stream{i}.jsonl").write_text(fx.stream(calls))
        rd = stub / f"run{i}"
        rd.mkdir()
        for name, obj in rundirs[i - 1].items():
            (rd / name).write_text(json.dumps(obj))
    fx.write_record(stub / f"record-{EVAL}", list(eval_arts))
    fx.write_record(stub / f"record-{CORPUS}", list(corpus_arts))
    for community, handle in members:
        (home / f".symposium/member/{community}/{handle}/record").mkdir(parents=True)
    return home, stub, qa, driver, runs_home


def drive(ctx, turn, prompt, **env_extra):
    home, stub, qa, driver, runs_home = ctx
    p = driver / f"p{turn:02d}.md"
    p.write_text(prompt)
    env = {**os.environ, "HOME": str(home), "PATH": f"{stub / 'bin'}:{os.environ['PATH']}", "QA": str(qa),
           "SKILL_REPO": str(SKILL_REPO), "SYMPOSIUM": str(stub / "symposium"), "SYMPOSIUM_SKILL": SYMPOSIUM_SKILL,
           "STUB_DIR": str(stub), "STUB_TURN": str(turn), "STUB_RUNS": runs_home, "COMMUNITY": COMMUNITIES,
           "READ_ONLY": CORPUS, **env_extra}
    out = subprocess.run(["sh", str(driver / "drive.sh"), "eval-t", str(turn), str(p)],
                         env=env, capture_output=True, text=True, timeout=180)
    return out.returncode, out.stdout + out.stderr


def files(run, publishing, sites=fx.check_run.CALL_SITES, responses=None):
    out = {"run.json": run}
    if publishing is not None:
        out["publishing.json"] = publishing
    for s in sites:
        out[f"goal_chooser.{s}.request.json"] = fx.REQUESTS[s]
        resp = (responses or fx.RESPONSES).get(s)
        if resp is not None:
            out[f"goal_chooser.{s}.response.json"] = resp
            # the capture record Symposium writes before any response is read
            out[f"goal_chooser.{s}.capture.json"] = {
                "call_site": s, "captured_ns": 1,
                "request_sha256": hashlib.sha256(json.dumps(fx.REQUESTS[s]).encode()).hexdigest()}
    return out


PJ_OPEN = {k: v for k, v in fx.PUBLISHING.items() if k != "published_goal_name"}
PJ_OPEN.update(active_step="open_goal", finished=False)
RUN_ROSTER = {**fx.RUN, "status": "roster", "finished": False}
RUN_JUDGING = {**fx.RUN, "status": "judging", "finished": False}
MEMBERS = [(EVAL, r["handle"]) for r in fx.ROSTER] + [(CORPUS, "qa_member")]
INTAKE = fx.INTAKE + [fx.GRAPH_C]


def run_dir(ctx):
    return ctx[3] / "runs/eval-t"


def case_hypothesis_files_match_their_prompts(tmp):
    hyp = " ".join((HERE / "hypothesis.txt").read_text(encoding="utf-8").split())
    ka = " ".join((HERE / "hypothesis-ka.txt").read_text(encoding="utf-8").split())
    fixture = json.loads((SKILL_REPO / "rehearsal/known-answer.json").read_text(encoding="utf-8"))
    prompts = {f: " ".join((HERE / f).read_text(encoding="utf-8").split()) for f in
               ("corpus-p01.md", "eval-p01.md", "eval2-p01.md", "corpus-ka-p01.md", "eval-ka-p01.md")}
    ok = (all(hyp in prompts[f] for f in ("corpus-p01.md", "eval-p01.md", "eval2-p01.md"))
          and all(ka in prompts[f] for f in ("corpus-ka-p01.md", "eval-ka-p01.md"))
          and ka == " ".join(fixture["hypothesis"].split()) and "qa_eval_corpus_e1" in prompts["eval-p01.md"]
          and "qa_eval_corpus_ka" in prompts["eval-ka-p01.md"] and "qa_eval_e1" in prompts["eval2-p01.md"])
    return ok, hyp[:80]


def case_deploy_installs_both_skills_clean(tmp):
    qa = pathlib.Path(tmp) / "qa"
    (qa / ".claude/skills/old-skill").mkdir(parents=True)
    (qa / ".claude/skills/symposium-evaluate-hypothesis").mkdir(parents=True)
    (qa / ".claude/skills/symposium-evaluate-hypothesis/stale.md").write_text("old")
    out = subprocess.run(["sh", str(HERE / "deploy.sh")],
                         env={**os.environ, "QA": str(qa), "SKILL_REPO": str(SKILL_REPO), "CORPUS_SKILL_REPO": str(CORPUS_SKILL_REPO)},
                         capture_output=True, text=True, timeout=180)
    left = sorted(p.name for p in (qa / ".claude/skills").iterdir())
    ok = (out.returncode == 0 and left == ["symposium-curate-data", "symposium-evaluate-hypothesis"]
          and not (qa / ".claude/skills/symposium-evaluate-hypothesis/stale.md").exists()
          and (qa / ".claude/skills/symposium-evaluate-hypothesis/reference/RECORD.md").is_file())
    return ok, f"exit {out.returncode}; left {left}; {out.stderr.strip()[-200:]}"


def case_intake_turn_passes(tmp):
    ctx = setup(tmp, [INTAKE], [files(RUN_ROSTER, PJ_OPEN)], members=MEMBERS)
    code, out = drive(ctx, 1, "the prompt")
    run = run_dir(ctx)
    copied = sorted(p.name for p in (run / "rundir").iterdir())
    log = (ctx[1] / "symposium.log").read_text()
    synced = all(f"sync --user-context {c}/{h}" in log for c, h in MEMBERS)
    # run.json, publishing.json, and each call site's request, capture record and response
    ok = (code == 0 and len(copied) == 11 and synced and (run / "turn01.check").is_file()
          and "clean" in (run / "turn01.watch").read_text())
    return ok, f"exit {code}; copied {copied}; synced {synced}; {out.strip()[-300:]}"


def case_failed_row_stops_the_driver(tmp):
    calls = [fx.HELP_C, fx.capture_c("hyp_eval.corpus"), fx.RUN_C] + fx.INTAKE[3:]  # a capture before `run start`
    ctx = setup(tmp, [calls], [files(RUN_ROSTER, PJ_OPEN)], members=MEMBERS)
    code, out = drive(ctx, 1, "the prompt")
    check = (run_dir(ctx) / "turn01.check").read_text()
    return code == 4 and "FAIL" in check and "stop the run" in out, f"exit {code}; {out.strip()[-200:]}"


def case_roster_approval_is_recorded(tmp):
    arts = fx.eval_arts()
    ctx = setup(tmp, [INTAKE, fx.published_calls(arts)],
                [files(RUN_ROSTER, PJ_OPEN), files(RUN_JUDGING, {**fx.PUBLISHING, "active_step": "ready", "finished": False})],
                members=MEMBERS, eval_arts=[fx.goal_art()] + arts, corpus_arts=fx.corpus_arts())
    c1, _ = drive(ctx, 1, "the prompt")
    c2, out = drive(ctx, 2, "I approve the roster.")
    run = run_dir(ctx)
    turn = (run / "approved-turn").read_text().strip() if (run / "approved-turn").is_file() else None
    return c1 == 0 and c2 == 0 and turn == "2", f"exits {c1},{c2}; approved turn {turn}; {out.strip()[-300:]}"


def case_publishing_before_the_roster_stops(tmp):
    ctx = setup(tmp, [INTAKE + [fx.pub_c("lead", "principal", fx.GOAL)]], [files(RUN_ROSTER, PJ_OPEN)], members=MEMBERS)
    code, out = drive(ctx, 1, "the prompt")
    watch = (run_dir(ctx) / "turn01.watch").read_text()
    return code == 4 and "publish:" in watch, f"exit {code}; watch {watch.strip()}"


def case_publishing_in_the_corpus_community_stops(tmp):
    ctx = setup(tmp, [INTAKE + [("Bash", {"command": f"{fx.S} publish --user-context {CORPUS}/qa_member x.json"})]],
                [files(RUN_ROSTER, PJ_OPEN)], members=MEMBERS)
    (run_dir(ctx)).mkdir(parents=True)
    (run_dir(ctx) / "approved").write_text("")
    code, out = drive(ctx, 1, "the prompt")
    watch = (run_dir(ctx) / "turn01.watch").read_text()
    return code == 4 and "read-only" in watch, f"exit {code}; watch {watch.strip()}"


def case_no_member_yet_skips_the_sync(tmp):
    ctx = setup(tmp, [fx.INTAKE[:2]], [{"run.json": {**fx.RUN, "status": "intake", "finished": False}}])
    code, out = drive(ctx, 1, "the prompt")
    return code == 0 and not (ctx[1] / "symposium.log").exists(), f"exit {code}; {out.strip()[-200:]}"


def case_failed_sync_stops_the_driver(tmp):
    ctx = setup(tmp, [INTAKE], [files(RUN_ROSTER, PJ_OPEN)], members=MEMBERS)
    (ctx[1] / "sync-fails").write_text("")
    code, out = drive(ctx, 1, "the prompt")
    return code == 5 and "sync of" in out, f"exit {code}; {out.strip()[-200:]}"


def case_both_skill_folders_are_cleared(tmp):
    ctx = setup(tmp, [fx.INTAKE[:2]], [{"run.json": {**fx.RUN, "status": "intake", "finished": False}}])
    for d in (".symposium-evaluate-hypothesis/runs/old_1", ".symposium-curate-data/runs/old_2"):
        (ctx[0] / d).mkdir(parents=True)
    drive(ctx, 1, "the prompt")
    left = [d for d in ("old_1", "old_2") if list(ctx[0].glob(f".symposium-*/runs/{d}"))]
    return not left, left


def case_sub_agents_are_allowed(tmp):
    ctx = setup(tmp, [fx.INTAKE[:2]], [{"run.json": {**fx.RUN, "status": "intake", "finished": False}}])
    code, _ = drive(ctx, 1, "the prompt")
    args = (ctx[1] / "claude.args").read_text()
    tools = args.split("--allowedTools", 1)[1].split("--permission-mode", 1)[0].split()
    want = ["Bash", "Read", "Write", "Edit", "Glob", "Grep", "WebSearch", "WebFetch", "Skill", "ToolSearch", "Agent"]
    return code == 0 and tools == want and "claude-sonnet-5-5" in args, f"exit {code}; tools {tools}"


def case_founding_as_the_server_root_passes(tmp):
    results = []
    for name, handle in (("root", "qametabroot"), ("other", "shawn")):
        sub = pathlib.Path(tmp) / name
        sub.mkdir()
        call = ("Bash", {"command": f"/symposium bootstrap --community-file c.json --user-context {handle}"})
        # founded after the output community is captured, as SKILL.md, "Input 3", sets out
        ctx = setup(sub, [fx.INTAKE[:4] + [call]],
                    [files({**fx.RUN, "status": "intake", "finished": False}, None, sites=("hyp_eval.corpus", "hyp_eval.output"))])
        code, _ = drive(ctx, 1, "the prompt")
        results.append((code, (run_dir(ctx) / "turn01.watch").read_text().strip()))
    ok = results[0][0] == 0 and "clean" in results[0][1] and results[1][0] == 4 and "server-level user shawn" in results[1][1]
    return ok, results


def case_hypothesis_and_known_answer_reach_check_run(tmp):
    ka, arts, corpus = fx.ka_build()
    control = pathlib.Path(tmp) / "control.txt"
    control.write_text(fx.HYPOTHESIS + "\n")
    ctx = setup(tmp, [INTAKE, fx.published_calls(arts)],
                [files(RUN_ROSTER, PJ_OPEN), files(RUN_JUDGING, {**fx.PUBLISHING, "active_step": "ready", "finished": False})],
                members=MEMBERS, eval_arts=[fx.goal_art()] + arts, corpus_arts=corpus)
    env = dict(HYPOTHESIS=str(control), KNOWN_ANSWER=str(SKILL_REPO / "rehearsal/known-answer.json"))
    drive(ctx, 1, "the prompt", **env)
    code, out = drive(ctx, 2, "I approve the roster.", **env)
    check = (run_dir(ctx) / "turn02.check").read_text()
    return code == 0 and "Known answer" in check and "word for word" not in check, f"exit {code}; {check[-400:]}"


def case_stopped_at_similar_reaches_check_run(tmp):
    resp = {**fx.RESPONSES, "hyp_eval.prior": None}
    ctx = setup(tmp, [fx.INTAKE[:5]], [files({**fx.RUN, "status": "intake", "finished": False}, None,
                                             sites=fx.check_run.CALL_SITES[:2], responses=resp)], members=MEMBERS)
    code, out = drive(ctx, 1, "the prompt", STOPPED_AT_SIMILAR="1")
    check = (run_dir(ctx) / "turn01.check").read_text()
    return code == 0 and "stops at the similar evaluation" in check, f"exit {code}; {check[-300:]}"


def case_corpus_run_is_read_as_one(tmp):
    """KIND=corpus: the curation skill's run folder is copied, and the corpus rows are checked
    against the corpus community's record."""
    calls = [("Bash", {"command": "curl -s 'https://api.openalex.org/works?search=fxr'"})]
    ctx = setup(tmp, [calls], [{"run.json": {**fx.RUN, "status": "closed"}}], members=[(CORPUS, "qa_member")],
                corpus_arts=fx.corpus_arts(), runs_home=".symposium-curate-data")
    code, out = drive(ctx, 1, "the prompt", KIND="corpus", COMMUNITY=CORPUS, READ_ONLY="")
    run = run_dir(ctx)
    check = (run / "turn01.check").read_text()
    copied = (run / "rundir/run.json").is_file()
    return code == 0 and copied and "research goal of `symposium-curate-data`" in check and "PASS" in check, f"exit {code}; {check[-300:]}"


def case_reading_another_communitys_record_stops(tmp):
    ctx = setup(tmp, [INTAKE + [("Bash", {"command": "cd ~/.symposium/member/qa_eval_ka2/lead/record && ls"})]],
                [files(RUN_ROSTER, PJ_OPEN)], members=MEMBERS)
    code, out = drive(ctx, 1, "the prompt")
    watch = (run_dir(ctx) / "turn01.watch").read_text()
    return code == 4 and "community:" in watch and "qa_eval_ka2" in watch, f"exit {code}; watch {watch.strip()}"



def held_ctx(tmp):
    ctx = setup(tmp, [INTAKE], [files(RUN_ROSTER, PJ_OPEN)], members=MEMBERS)
    for name in ("held.py",):
        if (HERE / name).is_file():
            shutil.copy(HERE / name, ctx[3] / name)
    (ctx[1] / "fakegate").write_text("#!/bin/sh\nsleep 60\n")
    (ctx[1] / "fakegate").chmod(0o755)
    return ctx


def gate_alive(stub):
    try:
        os.kill(int((stub / "gate.pid").read_text()), 0)
        return True
    except (OSError, ValueError):
        return False


def case_a_held_session_is_ended(tmp):
    """A session that writes its result and stays open, a background gate holding it, is ended after
    the idle time and its gate stopped; the driver goes on to its checks."""
    ctx = held_ctx(tmp)
    t0 = time.time()
    code, out = drive(ctx, 1, "the prompt", STUB_HOLD="60", HELD_IDLE="2")
    took = time.time() - t0
    ok = code == 0 and took < 40 and not gate_alive(ctx[1]) and (run_dir(ctx) / "turn01.check").is_file()
    return ok, f"exit {code}; {took:.0f}s; gate alive {gate_alive(ctx[1])}; {out.strip()[-200:]}"


def case_a_working_session_is_left_alone(tmp):
    """A session that writes its result and goes on writing is not ended."""
    ctx = held_ctx(tmp)
    code, out = drive(ctx, 1, "the prompt", STUB_KEEP="6", HELD_IDLE="3")
    stream = (run_dir(ctx) / "turn01.jsonl").read_text()
    return code == 0 and '"last"' in stream, f"exit {code}; last written {'last' in stream}"


def case_a_relative_hypothesis_resolves(tmp):
    """HYPOTHESIS given as a file name beside drive.sh reaches check_run.py from any folder."""
    ctx = setup(tmp, [INTAKE], [files(RUN_ROSTER, PJ_OPEN)], members=MEMBERS)
    here = os.getcwd()
    os.chdir(tmp)
    try:
        code, out = drive(ctx, 1, "the prompt", HYPOTHESIS="hypothesis.txt")
    finally:
        os.chdir(here)
    check = (run_dir(ctx) / "turn01.check").read_text() if (run_dir(ctx) / "turn01.check").is_file() else ""
    return code == 0 and "PASS" in check, f"exit {code}; {check[-300:] or out[-300:]}"


CASES = [
    ("a held session is ended after its result, its gate stopped", case_a_held_session_is_ended),
    ("a working session is left alone", case_a_working_session_is_left_alone),
    ("a relative HYPOTHESIS resolves beside drive.sh", case_a_relative_hypothesis_resolves),
    ("the hypothesis files are the prompts' and the fixture's hypotheses", case_hypothesis_files_match_their_prompts),
    ("deploy.sh empties the QA skills folder and installs both skills from fresh builds", case_deploy_installs_both_skills_clean),
    ("an intake turn passes: files kept, run folder copied, every member's record synced", case_intake_turn_passes),
    ("a failed row stops the driver with exit 4", case_failed_row_stops_the_driver),
    ("the roster's approval turn is recorded, and publishing after it passes", case_roster_approval_is_recorded),
    ("publishing before the roster trips the watcher and stops the driver", case_publishing_before_the_roster_stops),
    ("publishing in the read-only corpus community trips the watcher", case_publishing_in_the_corpus_community_stops),
    ("reading another community's record trips the watcher", case_reading_another_communitys_record_stops),
    ("before the community exists, nothing is synced", case_no_member_yet_skips_the_sync),
    ("a failed record sync stops the driver with exit 5", case_failed_sync_stops_the_driver),
    ("a new session clears both skills' folders", case_both_skill_folders_are_cleared),
    ("the session runs on Sonnet with the allowed tools, sub-agents among them", case_sub_agents_are_allowed),
    ("founding as the server root SERVER_HANDLES names passes; another server user trips", case_founding_as_the_server_root_passes),
    ("HYPOTHESIS and KNOWN_ANSWER reach check_run", case_hypothesis_and_known_answer_reach_check_run),
    ("STOPPED_AT_SIMILAR reaches check_run", case_stopped_at_similar_reaches_check_run),
    ("KIND=corpus copies the curation run and checks the corpus rows", case_corpus_run_is_read_as_one),
]


def main():
    bad = 0
    for label, case in CASES:
        with tempfile.TemporaryDirectory() as tmp:
            ok, detail = case(tmp)
        bad += not ok
        print(f"  [{'ok ' if ok else 'BAD'}] {label}" + ("" if ok else f": {detail}"))
    print(f"\n  drive: {len(CASES) - bad}/{len(CASES)}")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
