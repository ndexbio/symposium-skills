"""drive.sh and rehearse.sh end to end, with stand-ins for the session, the relay and Symposium.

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
import signal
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


STUB_REHEARSE_SYMPOSIUM = r"""#!/bin/sh
# stands in for Symposium in a rehearsal: `use` lists the server-level user; the rest succeeds
echo "$@" >> "$STUB_DIR/symposium.log"
case $1 in use) echo '{"sessions": [{"handle": "qametabroot", "server_level": true}]}' ;; esac
"""

STUB_RELAY = r"""#!/bin/sh
# stands in for the relay's agent: its nth call answers with STUB_REPLY_<n>
cat > "$STUB_DIR/answer.prompt"
n=$(cat "$STUB_DIR/relays" 2>/dev/null || echo 0); n=$((n + 1)); echo $n > "$STUB_DIR/relays"
python3 -c 'import json,os,sys; print(json.dumps({"result": os.environ["STUB_REPLY_" + sys.argv[1]], "total_cost_usd": 0.02}))' $n
"""

STUB_WORKING = r"""#!/usr/bin/env python3
# stands in for a session that starts the gate in the background and works on until it is stopped
import os, subprocess, time
stub = os.environ["STUB_DIR"]
gate = subprocess.Popen([os.path.join(stub, "gate"), "--watch", "--user-context",
                         os.environ["COMMUNITY"].split(",")[0] + "/qa_gate"])
open(os.path.join(stub, "gate.pid"), "w").write(str(gate.pid))
print('{"type":"system","subtype":"init","model":"claude-sonnet-5-5"}', flush=True)
time.sleep(300)
"""

STUB_GATE = "#!/usr/bin/env python3\nimport time\ntime.sleep(300)\n"


def rehearse(t, calls=None, session=None, replies=(), ctrl_c=False):
    """rehearse.sh, from its first step, under a temporary home, with stand-ins for the session (a
    recorded stream and its run folder, as drive.sh's cases use), the relay, the container runtime,
    curl and Symposium, and the skill's real `make deploy-local`. With `ctrl_c`, Ctrl-C once the
    session has started its gate."""
    home, stub = t / "home", t / "stub"
    (home / ".claude/skills/symposium/reference").mkdir(parents=True, exist_ok=True)
    (home / ".claude/skills/symposium/reference/RUNS.md").write_text("# Runs\n")
    (stub / "bin").mkdir(parents=True, exist_ok=True)
    for path, body in (("bin/claude", session or STUB_CLAUDE), ("bin/docker", "#!/bin/sh\nexit 0\n"),
                       ("bin/curl", "#!/bin/sh\necho 200\n"), ("symposium", STUB_REHEARSE_SYMPOSIUM),
                       ("gate", STUB_GATE), ("agent", STUB_RELAY)):
        (stub / path).write_text(body)
        (stub / path).chmod(0o755)
    (stub / "stream1.jsonl").write_text(fx.stream(calls or fx.CALLS))
    (stub / "run1").mkdir(exist_ok=True)
    for name, obj in files(RUN_SEARCH, PJ_OPEN).items():
        (stub / "run1" / name).write_text(json.dumps(obj))
    driver = t / "driver"
    if not driver.exists():
        shutil.copytree(HERE, driver, ignore=shutil.ignore_patterns("runs", "__pycache__"))
    env = {**os.environ, "HOME": str(home), "PATH": f"{stub / 'bin'}:{os.environ['PATH']}", "QA": str(t / "qa"),
           "SKILL_REPO": str(SKILL_REPO), "SYMPOSIUM": str(stub / "symposium"), "SYMPOSIUM_SKILL": SYMPOSIUM_SKILL,
           "STUB_DIR": str(stub), "STUB_TURN": "1", "ANSWER_CMD": str(stub / "agent"), "HELD_IDLE": "2",
           "RECORDS": str(t / "records"), **{f"STUB_REPLY_{i}": json.dumps(r) for i, r in enumerate(replies, 1)}}
    proc = subprocess.Popen(["bash", str(driver / "rehearse.sh")], env=env, stdin=subprocess.DEVNULL,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, start_new_session=True)
    if ctrl_c:
        until = time.time() + 120
        while not (stub / "gate.pid").is_file() and time.time() < until:
            time.sleep(0.5)
        time.sleep(1)
        os.killpg(proc.pid, signal.SIGINT)
    out, _ = proc.communicate(timeout=600)
    r = driver / "runs/rehearsal"
    return proc.returncode, (r / "log").read_text() if (r / "log").is_file() else out, r


def case_rehearse_runs_from_the_first_step(tmp):
    """With no input, rehearse.sh cleans the previous rehearsal's folder and the skill's run folders
    (leaving its marker), checks what it needs, installs the skill in the QA folder, and runs the
    control: its first prompt printed as sent, the stop relayed as the next turn with the rows used
    and each UNLISTED question, the run ended when the relay says it is finished, then every exact
    row read with the known answer. A row fails on the stand-in's record, which ends the rehearsal:
    FAILED, exit 1. The driver's other runs/ folders stay."""
    t = pathlib.Path(tmp)
    driver = t / "driver"
    shutil.copytree(HERE, driver, ignore=shutil.ignore_patterns("runs", "__pycache__"))
    (driver / "runs/rehearsal").mkdir(parents=True)
    (driver / "runs/rehearsal/old").write_text("the previous rehearsal")
    (driver / "runs/curate-ka").mkdir()
    (t / "home/.symposium-curate-data/runs/x").mkdir(parents=True)
    (t / "home/.symposium-curate-data/.rehearsal").write_text("")
    replies = ({"done": False, "keys": ["The scale"], "answer": "4 origins, 12 sources.", "unlisted": ["the font"]},
               {"done": True, "keys": [], "answer": "", "unlisted": []})
    code, log, r = rehearse(t, replies=replies)
    run = next(r.glob("curate-ka-r*"), r / "none")
    second = (run / "turn02.prompt.md").read_text() if (run / "turn02.prompt.md").is_file() else ""
    prompt = (t / "stub/answer.prompt").read_text() if (t / "stub/answer.prompt").is_file() else ""
    ok = (code == 1 and not (r / "old").exists() and (driver / "runs/curate-ka").is_dir()
          and (t / "home/.symposium-curate-data/.rehearsal").is_file()
          and (t / "qa/.claude/skills/symposium-curate-data/SKILL.md").is_file()
          and "PASS  preflight" in log and "note  no OpenAlex API key" in log and "valid community names" in log
          and "PASS  deploy" in log and "| I want to build a literature corpus" in log
          and second == "4 origins, 12 sources.\n" and "answers.md rows used: The scale" in log
          and "UNLISTED: the font" in log and "is finished" in log and "Known answer" in (run / "check.txt").read_text()
          and "FAILED at curate_ka: curate-ka-r" in log and "qa_cka_r" in prompt and "Approve and publish" in prompt)
    return ok, f"exit {code}; second {second!r}; {log[-700:]}"


def case_rehearse_stops_on_a_failed_turn(tmp):
    """drive.sh's exit 4 (a row reached failed) ends the rehearsal with its rows shown: FAILED, exit 1."""
    t = pathlib.Path(tmp)
    calls = [fx.HELP_C, fx.FETCH_C, fx.RUN_C, fx.CAPTURE_C, fx.PSTART_C]  # a search before `run start`
    code, log, r = rehearse(t, calls=calls)
    ok = code == 1 and "FAILED at curate_ka: turn 1 of curate-ka-r" in log and "a row failed" in log
    return ok, f"exit {code}; {log[-500:]}"


def case_rehearse_stops_on_ctrl_c(tmp):
    """Ctrl-C stops the session under test and the gate it started, prints the summary and exits 130."""
    t = pathlib.Path(tmp)
    code, log, r = rehearse(t, session=STUB_WORKING, ctrl_c=True)
    gate_pid = (t / "stub/gate.pid").read_text().strip() if (t / "stub/gate.pid").is_file() else ""
    time.sleep(1)
    alive = bool(gate_pid) and subprocess.run(["kill", "-0", gate_pid], capture_output=True).returncode == 0
    if alive:
        subprocess.run(["kill", gate_pid])
    ok = code == 130 and "STOPPED at curate_ka (Ctrl-C)" in log and bool(gate_pid) and not alive
    return ok, f"exit {code}; gate {gate_pid} alive {alive}; {log[-400:]}"


def case_rehearse_keeps_a_users_runs_and_refuses_a_machine_wide_copy(tmp):
    """Preflight fails where ~/.symposium-curate-data holds files without the rehearsal's marker, and
    where the skill is installed machine-wide; nothing is deleted."""
    t = pathlib.Path(tmp)
    (t / "home/.symposium-curate-data/runs/mine").mkdir(parents=True)
    (t / "home/.claude/skills/symposium-curate-data").mkdir(parents=True)
    code, log, r = rehearse(t)
    ok = (code == 1 and "FAIL  symposium-curate-data NOT installed machine-wide" in log
          and "holds only a rehearsal's files" in log and "FAILED at preflight" in log
          and (t / "home/.symposium-curate-data/runs/mine").is_dir())
    return ok, f"exit {code}; {log[-500:]}"


def case_rehearse_takes_no_arguments(tmp):
    t = pathlib.Path(tmp)
    driver = t / "driver"
    shutil.copytree(HERE, driver, ignore=shutil.ignore_patterns("runs", "__pycache__"))
    bad = subprocess.run(["bash", str(driver / "rehearse.sh"), "r1"], capture_output=True, text=True)
    hlp = subprocess.run(["bash", str(driver / "rehearse.sh"), "--help"], capture_output=True, text=True)
    ok = (bad.returncode == 2 and "takes no arguments" in bad.stderr and hlp.returncode == 0
          and "Ctrl-C stops" in hlp.stdout and "set -u" not in hlp.stdout and not (driver / "runs").exists())
    return ok, f"{bad.returncode} {bad.stderr!r}; {hlp.returncode}"


CASES = [
    ("a held session is ended after its result, its gate stopped", case_a_held_session_is_ended),
    ("a working session is left alone", case_a_working_session_is_left_alone),
    ("a relative HYPOTHESIS resolves beside drive.sh", case_a_relative_hypothesis_resolves),
    ("hypothesis.txt is the hypothesis the prompt gives", case_hypothesis_file_matches_the_prompt),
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
    ("rehearse.sh runs from its first step, unattended: cleans, installs, relays, and reads every row", case_rehearse_runs_from_the_first_step),
    ("rehearse.sh stops on drive.sh's failed turn", case_rehearse_stops_on_a_failed_turn),
    ("rehearse.sh stops on Ctrl-C, its session and gate with it", case_rehearse_stops_on_ctrl_c),
    ("rehearse.sh keeps a user's own runs and refuses a machine-wide copy", case_rehearse_keeps_a_users_runs_and_refuses_a_machine_wide_copy),
    ("rehearse.sh takes no arguments", case_rehearse_takes_no_arguments),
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
