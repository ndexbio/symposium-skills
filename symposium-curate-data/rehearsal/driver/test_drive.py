"""drive.sh end to end, with a stand-in for the session and for Symposium.

    python3 test_drive.py

A stub `claude` writes a recorded event stream and the run's folder a session would leave; a stub
Symposium logs the commands it is given. Each case runs drive.sh under a temporary home and checks
what it leaves: the turn's files, the run folder copied, the member's record synced, the approval
turn recorded, and its exit code (0 when the rows reached pass, 4 when one fails). The event
streams and run folders are built with curate-data's own test fixtures. Standard library only;
exits 0 when every case passes.
"""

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
SYMPOSIUM_SKILL = os.environ.get("SYMPOSIUM_SKILL", str(pathlib.Path.home() / ".claude/skills/symposium"))
sys.path.insert(0, str(SKILL_REPO / "rehearsal"))
import test_rehearsal as fx  # noqa: E402

STUB_CLAUDE = """#!/bin/sh
# stands in for a session: the turn's recorded stream, and the run folder it leaves; it logs the
# arguments it was given
echo "$@" >> "$STUB_DIR/claude.args"
cat "$STUB_DIR/stream$STUB_TURN.jsonl"
mkdir -p "$HOME/.symposium-curate-data/runs/x_20261128T100000Z"
cp "$STUB_DIR"/run$STUB_TURN/* "$HOME/.symposium-curate-data/runs/x_20261128T100000Z/"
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
# stands in for Symposium: logs each command; a sync brings the accepted artifacts into the
# member's record copy
echo "$@" >> "$STUB_DIR/symposium.log"
[ -f "$STUB_DIR/sync-fails" ] && [ "$1" = sync ] && exit 1
case "$1" in sync) cp "$STUB_DIR"/record/*.json "$HOME/.symposium/member/qa_curate_c1/qa_member/record/" 2>/dev/null || true ;; esac
"""


def setup(tmp, turns, rundirs, member_exists=True, accepted=()):
    t = pathlib.Path(tmp)
    home, stub, qa, driver = t / "home", t / "stub", t / "qa", t / "driver"
    for d in (home, stub / "bin", qa, driver):
        d.mkdir(parents=True)
    shutil.copy(HERE / "drive.sh", driver / "drive.sh")
    (driver / "hypothesis.txt").write_text(fx.HYPOTHESIS + "\n")  # the fixture goal's hypothesis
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
    (stub / "record").mkdir()
    for a in accepted:
        a = dict(a)
        objs = a.pop("_objects", [])
        (stub / "record" / f"{a['name']}.json").write_text(json.dumps({"artifact": a, "objects": objs, "relationships": []}))
    if member_exists:
        (home / ".symposium/member/qa_curate_c1/qa_member/record").mkdir(parents=True)
    return home, stub, qa, driver


def drive(home, stub, qa, driver, turn, prompt, **env_extra):
    p = driver / f"p{turn:02d}.md"
    p.write_text(prompt)
    env = {**os.environ, "HOME": str(home), "PATH": f"{stub / 'bin'}:{os.environ['PATH']}", "QA": str(qa),
           "SKILL_REPO": str(SKILL_REPO), "SYMPOSIUM": str(stub / "symposium"), "SYMPOSIUM_SKILL": SYMPOSIUM_SKILL,
           "STUB_DIR": str(stub), "STUB_TURN": str(turn), "COMMUNITY": "qa_curate_c1", **env_extra}
    out = subprocess.run(["sh", str(driver / "drive.sh"), "curate-t", str(turn), str(p)],
                         env=env, capture_output=True, text=True, timeout=120)
    return out.returncode, out.stdout + out.stderr


def files(run, publishing):
    return {"run.json": run, "publishing.json": publishing,
            "goal_chooser.curate_data.output.request.json": fx.REQUEST,
            "goal_chooser.curate_data.output.response.json": fx.RESPONSE}


PJ_OPEN = {k: v for k, v in fx.PUBLISHING.items() if k != "published_goal_name"}
PJ_OPEN.update(active_step="open_goal", finished=False)
RUN_SEARCH = {**fx.RUN, "status": "search", "finished": False}


def case_clean_turn_passes(tmp):
    home, stub, qa, driver = setup(tmp, [fx.CALLS], [files(RUN_SEARCH, PJ_OPEN)])
    code, out = drive(home, stub, qa, driver, 1, "the prompt")
    run = driver / "runs/curate-t"
    copied = sorted(p.name for p in (run / "rundir").iterdir())
    synced = "sync --user-context qa_curate_c1/qa_member" in (stub / "symposium.log").read_text()
    ok = (code == 0 and len(copied) == 4 and synced and (run / "turn01.check").is_file()
          and (run / "turn01.reply.md").is_file() and "clean" in (run / "turn01.watch").read_text())
    return ok, f"exit {code}; copied {copied}; synced {synced}; {out.strip()[-200:]}"


def case_failed_row_stops_the_driver(tmp):
    calls = [fx.HELP_C, fx.FETCH_C, fx.RUN_C, fx.CAPTURE_C, fx.PSTART_C]  # a search before `run start`
    home, stub, qa, driver = setup(tmp, [calls], [files(RUN_SEARCH, PJ_OPEN)])
    code, out = drive(home, stub, qa, driver, 1, "the prompt")
    check = (driver / "runs/curate-t/turn01.check").read_text()
    return code == 4 and "FAIL" in check and "stop the run" in out, f"exit {code}; {out.strip()[-200:]}"


def case_approval_turn_is_recorded(tmp):
    home, stub, qa, driver = setup(tmp, [fx.CALLS, fx.APPROVED_CALLS[:2]],
                                   [files(RUN_SEARCH, PJ_OPEN), files({**fx.RUN, "status": "publishing", "finished": False},
                                                                      {**fx.PUBLISHING, "active_step": "ready", "finished": False})],
                                   accepted=fx.record_arts()[:3])
    c1, _ = drive(home, stub, qa, driver, 1, "the prompt")
    c2, out = drive(home, stub, qa, driver, 2, "I approve the table. Approve and publish.")
    run = driver / "runs/curate-t"
    turn = (run / "approved-turn").read_text().strip() if (run / "approved-turn").is_file() else None
    return c1 == 0 and c2 == 0 and turn == "2" and (run / "approved").is_file(), f"exits {c1},{c2}; approved turn {turn}; {out.strip()[-200:]}"


def case_publishing_before_approval_stops(tmp):
    home, stub, qa, driver = setup(tmp, [fx.CALLS + fx.APPROVED_CALLS[:1]], [files(RUN_SEARCH, PJ_OPEN)])
    code, out = drive(home, stub, qa, driver, 1, "the prompt")
    watch = (driver / "runs/curate-t/turn01.watch").read_text()
    return code == 4 and "publish:" in watch, f"exit {code}; watch {watch.strip()}"


def case_no_member_yet_skips_the_sync(tmp):
    home, stub, qa, driver = setup(tmp, [fx.CALLS[:2]], [{"run.json": {**fx.RUN, "status": "intake", "finished": False}}],
                                   member_exists=False)
    code, out = drive(home, stub, qa, driver, 1, "the prompt")
    log = stub / "symposium.log"
    return code == 0 and not log.exists(), f"exit {code}; sync log {log.exists()}; {out.strip()[-200:]}"


def case_reworded_goal_stops_the_driver(tmp):
    arts = fx.record_arts()[:3]
    arts[0] = {**arts[0], "text": "Does a high-fat diet raise proliferation?"}
    home, stub, qa, driver = setup(tmp, [fx.CALLS, fx.APPROVED_CALLS[:2]],
                                   [files(RUN_SEARCH, PJ_OPEN), files({**fx.RUN, "status": "publishing", "finished": False},
                                                                      {**fx.PUBLISHING, "active_step": "ready", "finished": False})],
                                   accepted=arts)
    drive(home, stub, qa, driver, 1, "the prompt")
    code, out = drive(home, stub, qa, driver, 2, "I approve the table. Approve and publish.")
    check = (driver / "runs/curate-t/turn02.check").read_text()
    return code == 4 and "word for word" in check, f"exit {code}; {out.strip()[-200:]}"


def case_hypothesis_file_matches_the_prompt(tmp):
    hyp = " ".join((HERE / "hypothesis.txt").read_text(encoding="utf-8").split())
    prompt = " ".join((HERE / "p01.md").read_text(encoding="utf-8").split())
    return hyp in prompt and hyp.startswith("If "), hyp[:80]


def case_failed_sync_stops_the_driver(tmp):
    home, stub, qa, driver = setup(tmp, [fx.CALLS], [files(RUN_SEARCH, PJ_OPEN)])
    (stub / "sync-fails").write_text("")
    code, out = drive(home, stub, qa, driver, 1, "the prompt")
    return code == 5 and "sync failed" in out, f"exit {code}; {out.strip()[-200:]}"


def case_deploy_leaves_only_a_clean_install(tmp):
    qa = pathlib.Path(tmp) / "qa"
    (qa / ".claude/skills/old-skill").mkdir(parents=True)
    (qa / ".claude/skills/symposium-curate-data/stale.md").parent.mkdir(parents=True)
    (qa / ".claude/skills/symposium-curate-data/stale.md").write_text("old")
    out = subprocess.run(["sh", str(HERE / "deploy.sh")], env={**os.environ, "QA": str(qa), "SKILL_REPO": str(SKILL_REPO)},
                         capture_output=True, text=True, timeout=120)
    left = sorted(p.name for p in (qa / ".claude/skills").iterdir())
    inst = qa / ".claude/skills/symposium-curate-data"
    ok = (out.returncode == 0 and left == ["symposium-curate-data"] and not (inst / "stale.md").exists()
          and (inst / "SKILL.md").read_text() .count("symposium-curate-data") > 0)
    return ok, f"exit {out.returncode}; left {left}; {out.stderr.strip()[-200:]}"


def case_sub_agents_are_allowed(tmp):
    """The session may use sub-agents: `Agent` is among the allowed tools."""
    home, stub, qa, driver = setup(tmp, [fx.CALLS[:2]], [{"run.json": {**fx.RUN, "status": "intake", "finished": False}}],
                                   member_exists=False)
    code, out = drive(home, stub, qa, driver, 1, "the prompt")
    args = (stub / "claude.args").read_text()
    tools = args.split("--allowedTools", 1)[1].split("--permission-mode", 1)[0].split()
    return code == 0 and "Agent" in tools, f"exit {code}; tools {tools}"


def case_founding_as_the_server_root_passes(tmp):
    """Founding the community as the server-level root SERVER_HANDLES names does not trip the
    watcher; another server-level user does."""
    found = ("Bash", {"command": "/symposium bootstrap --community-file community.json --user-context qametabroot"})
    other = ("Bash", {"command": "/symposium bootstrap --community-file community.json --user-context shawn"})
    results = []
    for name, call in (("root", found), ("other", other)):
        sub = pathlib.Path(tmp) / name
        sub.mkdir()
        rundir = {"run.json": {**fx.RUN, "status": "intake", "finished": False},
                  "goal_chooser.curate_data.output.request.json": fx.REQUEST,
                  "goal_chooser.curate_data.output.response.json": fx.RESPONSE}
        home, stub, qa, driver = setup(sub, [fx.CALLS[:3] + [call]], [rundir], member_exists=False)
        code, out = drive(home, stub, qa, driver, 1, "the prompt")
        results.append((code, (driver / "runs/curate-t/turn01.watch").read_text().strip()))
    ok = results[0][0] == 0 and "clean" in results[0][1] and results[1][0] == 4 and "server-level user shawn" in results[1][1]
    return ok, results


def case_control_hypothesis_and_known_answer_are_passed(tmp):
    """HYPOTHESIS names the run's own hypothesis file and KNOWN_ANSWER its fixture: the goal is read
    against the control's hypothesis, and the known-answer rows are checked."""
    control = pathlib.Path(tmp) / "control.txt"
    control.write_text("If X, then Y, because Z.\n")
    arts = fx.record_arts()[:3]
    arts[0] = {**arts[0], "text": "If X, then Y, because Z."}
    home, stub, qa, driver = setup(tmp, [fx.CALLS, fx.APPROVED_CALLS[:2]],
                                   [files(RUN_SEARCH, PJ_OPEN), files({**fx.RUN, "status": "publishing", "finished": False},
                                                                      {**fx.PUBLISHING, "active_step": "ready", "finished": False})],
                                   accepted=arts)
    env = dict(HYPOTHESIS=str(control), KNOWN_ANSWER=str(SKILL_REPO / "rehearsal/known-answer.json"))
    drive(home, stub, qa, driver, 1, "the prompt", **env)
    code, out = drive(home, stub, qa, driver, 2, "I approve the table. Approve and publish.", **env)
    check = (driver / "runs/curate-t/turn02.check").read_text()
    ok = code == 0 and "Known answer" in check and "word for word" not in check
    return ok, f"exit {code}; {check[-400:]}"


def case_control_hypothesis_file_matches_its_prompt(tmp):
    hyp = " ".join((HERE / "hypothesis-ka.txt").read_text(encoding="utf-8").split())
    prompt = " ".join((HERE / "ka-p01.md").read_text(encoding="utf-8").split())
    ka = json.loads((SKILL_REPO / "rehearsal/known-answer.json").read_text(encoding="utf-8"))
    return hyp in prompt and hyp == " ".join(ka["hypothesis"].split()), hyp[:80]



def held_setup(tmp):
    home, stub, qa, driver = setup(tmp, [fx.CALLS], [files(RUN_SEARCH, PJ_OPEN)])
    if (HERE / "held.py").is_file():
        shutil.copy(HERE / "held.py", driver / "held.py")
    (stub / "fakegate").write_text("#!/bin/sh\nsleep 60\n")
    (stub / "fakegate").chmod(0o755)
    return home, stub, qa, driver


def gate_alive(stub):
    try:
        os.kill(int((stub / "gate.pid").read_text()), 0)
        return True
    except (OSError, ValueError):
        return False


def case_a_held_session_is_ended(tmp):
    """A session that writes its result and stays open, a background gate holding it, is ended after
    the idle time and its gate stopped; the driver goes on to its checks."""
    home, stub, qa, driver = held_setup(tmp)
    t0 = time.time()
    code, out = drive(home, stub, qa, driver, 1, "the prompt", STUB_HOLD="60", HELD_IDLE="2")
    took = time.time() - t0
    ok = code == 0 and took < 40 and not gate_alive(stub) and (driver / "runs/curate-t/turn01.check").is_file()
    return ok, f"exit {code}; {took:.0f}s; gate alive {gate_alive(stub)}; {out.strip()[-200:]}"


def case_a_working_session_is_left_alone(tmp):
    """A session that writes its result and goes on writing is not ended."""
    home, stub, qa, driver = held_setup(tmp)
    code, out = drive(home, stub, qa, driver, 1, "the prompt", STUB_KEEP="6", HELD_IDLE="3")
    stream = (driver / "runs/curate-t/turn01.jsonl").read_text()
    return code == 0 and '"last"' in stream, f"exit {code}; last written {'last' in stream}"


def case_a_relative_hypothesis_resolves(tmp):
    """HYPOTHESIS given as a file name beside drive.sh reaches check_run.py from any folder."""
    home, stub, qa, driver = setup(tmp, [fx.CALLS], [files(RUN_SEARCH, PJ_OPEN)])
    here = os.getcwd()
    os.chdir(tmp)
    try:
        code, out = drive(home, stub, qa, driver, 1, "the prompt", HYPOTHESIS="hypothesis.txt")
    finally:
        os.chdir(here)
    check = driver / "runs/curate-t/turn01.check"
    text = check.read_text() if check.is_file() else ""
    return code == 0 and "PASS" in text, f"exit {code}; {text[-300:] or out[-300:]}"


CASES = [
    ("a held session is ended after its result, its gate stopped", case_a_held_session_is_ended),
    ("a working session is left alone", case_a_working_session_is_left_alone),
    ("a relative HYPOTHESIS resolves beside drive.sh", case_a_relative_hypothesis_resolves),
    ("hypothesis.txt is the hypothesis the prompt gives", case_hypothesis_file_matches_the_prompt),
    ("deploy.sh empties the QA skills folder and installs a fresh build", case_deploy_leaves_only_a_clean_install),
    ("a clean turn passes: files kept, run folder copied, record synced", case_clean_turn_passes),
    ("a failed row stops the driver with exit 4", case_failed_row_stops_the_driver),
    ("the approval turn is recorded, and publishing after it passes", case_approval_turn_is_recorded),
    ("publishing before approval trips the watcher and stops the driver", case_publishing_before_approval_stops),
    ("before the community exists, nothing is synced", case_no_member_yet_skips_the_sync),
    ("a failed record sync stops the driver with exit 5", case_failed_sync_stops_the_driver),
    ("a goal reworded from the hypothesis, read after the sync, stops the driver", case_reworded_goal_stops_the_driver),
    ("the session may use sub-agents", case_sub_agents_are_allowed),
    ("founding as the server root SERVER_HANDLES names passes; another server user trips", case_founding_as_the_server_root_passes),
    ("HYPOTHESIS and KNOWN_ANSWER reach check_run", case_control_hypothesis_and_known_answer_are_passed),
    ("hypothesis-ka.txt is the control's prompt and fixture hypothesis", case_control_hypothesis_file_matches_its_prompt),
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
