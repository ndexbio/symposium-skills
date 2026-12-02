"""drive.sh and rehearse.sh end to end, with stand-ins for the session, the relay and Symposium.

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
import signal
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
          and ka == " ".join(fixture["hypothesis"].split()) and "<CORPUS>" in prompts["eval-p01.md"]
          and "<CORPUS>" in prompts["eval-ka-p01.md"] and "<CORPUS>" in prompts["eval2-p01.md"]
          and "<EVAL>" in prompts["eval2-p01.md"] and not any("qa_eval" in t for t in prompts.values()))
    return ok, hyp[:80]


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
    marked = all((ctx[0] / h / ".rehearsal").is_file() for h in (".symposium-evaluate-hypothesis", ".symposium-curate-data"))
    return not left and marked, f"left {left}; markers {marked}"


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


def rehearse(t, stream=None, session=None, replies=(), ctrl_c=False):
    """rehearse.sh, from its first step, under a temporary home, with stand-ins for the session (a
    recorded stream), the relay, the container runtime, curl and Symposium, and both skills' real
    `make deploy-local`. With `ctrl_c`, Ctrl-C once the session has started its gate."""
    home, stub = t / "home", t / "stub"
    (home / ".claude/skills/symposium/reference").mkdir(parents=True, exist_ok=True)
    (home / ".claude/skills/symposium/reference/RUNS.md").write_text("# Runs\n")
    (stub / "bin").mkdir(parents=True, exist_ok=True)
    for path, body in (("bin/claude", session or STUB_CLAUDE), ("bin/docker", "#!/bin/sh\nexit 0\n"),
                       ("bin/curl", "#!/bin/sh\necho 200\n"), ("symposium", STUB_REHEARSE_SYMPOSIUM),
                       ("gate", STUB_GATE), ("agent", STUB_RELAY)):
        (stub / path).write_text(body)
        (stub / path).chmod(0o755)
    (stub / "stream1.jsonl").write_text(stream or fx.stream([fx.HELP_C]))
    (stub / "run1").mkdir(exist_ok=True)
    driver = t / "driver"
    if not driver.exists():
        shutil.copytree(HERE, driver, ignore=shutil.ignore_patterns("runs", "__pycache__"))
    env = {**os.environ, "HOME": str(home), "PATH": f"{stub / 'bin'}:{os.environ['PATH']}", "QA": str(t / "qa"),
           "SKILL_REPO": str(SKILL_REPO), "CORPUS_SKILL_REPO": str(CORPUS_SKILL_REPO), "SYMPOSIUM": str(stub / "symposium"),
           "SYMPOSIUM_SKILL": SYMPOSIUM_SKILL, "STUB_DIR": str(stub), "STUB_TURN": "1",
           "STUB_RUNS": ".symposium-curate-data", "ANSWER_CMD": str(stub / "agent"), "HELD_IDLE": "2",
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
    """With no input, rehearse.sh cleans the previous rehearsal's folder and both skills' run folders
    (leaving their markers), checks what it needs, installs both skills in the QA folder, and runs
    the first corpus: its first prompt printed as sent, the stop relayed as the next turn with the
    rows used and each UNLISTED question, the run ended when the relay says it is finished, then every
    corpus row read. A row fails on the stand-in's record, which ends the rehearsal: FAILED, exit 1.
    The driver's other runs/ folders stay."""
    t = pathlib.Path(tmp)
    driver = t / "driver"
    shutil.copytree(HERE, driver, ignore=shutil.ignore_patterns("runs", "__pycache__"))
    (driver / "runs/rehearsal").mkdir(parents=True)
    (driver / "runs/rehearsal/old").write_text("the previous rehearsal")
    (driver / "runs/eval-1").mkdir()
    for h in (".symposium-evaluate-hypothesis", ".symposium-curate-data"):
        (t / "home" / h / "runs/x").mkdir(parents=True)
        (t / "home" / h / ".rehearsal").write_text("")
    replies = ({"done": False, "keys": ["The scale"], "answer": "4 origins, 12 sources.", "unlisted": ["the colour"]},
               {"done": True, "keys": [], "answer": "", "unlisted": []})
    code, log, r = rehearse(t, replies=replies)
    run = next(r.glob("corpus-1-r*"), r / "none")
    second = (run / "turn02.prompt.md").read_text() if (run / "turn02.prompt.md").is_file() else ""
    prompt = (t / "stub/answer.prompt").read_text() if (t / "stub/answer.prompt").is_file() else ""
    homes = [t / "home" / h for h in (".symposium-evaluate-hypothesis", ".symposium-curate-data")]
    ok = (code == 1 and not (r / "old").exists() and (driver / "runs/eval-1").is_dir()
          and all((h / ".rehearsal").is_file() and not (h / "runs/x").exists() for h in homes)
          and (t / "qa/.claude/skills/symposium-evaluate-hypothesis/SKILL.md").is_file()
          and (t / "qa/.claude/skills/symposium-curate-data/SKILL.md").is_file()
          and "PASS  preflight" in log and "note  no OpenAlex API key" in log and "valid community names" in log
          and "PASS  deploy" in log and "| I want to build a literature corpus" in log
          and second == "4 origins, 12 sources.\n" and "answers.md rows used: The scale" in log
          and "UNLISTED: the colour" in log and "is finished" in log and (run / "check.txt").is_file()
          and "FAILED at corpus_1: corpus-1-r" in log and "qa_ecorp_r" in prompt and "Approve and publish" in prompt)
    return ok, f"exit {code}; second {second!r}; {log[-700:]}"


def case_rehearse_stops_on_a_failed_turn(tmp):
    """drive.sh's exit 4 (the watcher stopped a session on the wrong model) ends the rehearsal:
    FAILED, exit 1."""
    t = pathlib.Path(tmp)
    code, log, r = rehearse(t, stream=fx.stream([fx.HELP_C], model="claude-opus-5-5"))
    ok = code == 1 and "FAILED at corpus_1: turn 1 of corpus-1-r" in log and "the watcher stopped" in log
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
    ok = code == 130 and "STOPPED at corpus_1 (Ctrl-C)" in log and bool(gate_pid) and not alive
    return ok, f"exit {code}; gate {gate_pid} alive {alive}; {log[-400:]}"


def case_rehearse_keeps_a_users_runs_and_refuses_a_machine_wide_copy(tmp):
    """Preflight fails where either skill's folder holds files without the rehearsal's marker, and
    where either skill is installed machine-wide; nothing is deleted."""
    t = pathlib.Path(tmp)
    (t / "home/.symposium-curate-data/runs/mine").mkdir(parents=True)
    (t / "home/.claude/skills/symposium-evaluate-hypothesis").mkdir(parents=True)
    code, log, r = rehearse(t)
    ok = (code == 1 and "FAIL  symposium-evaluate-hypothesis NOT installed machine-wide" in log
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
    ("the hypothesis files are the prompts' and the fixture's hypotheses", case_hypothesis_files_match_their_prompts),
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
