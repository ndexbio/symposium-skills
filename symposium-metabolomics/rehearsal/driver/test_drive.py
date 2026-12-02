"""The driver's scripts end to end, with stand-ins for the session, the relay and Symposium.

    python3 test_drive.py

A stub `claude` writes a short event stream and logs the arguments it was given. Each case runs
drive.sh under a temporary home and checks what it leaves: the turn's files, the session created
and then resumed, the approval flag, the watcher's verdict, a held session ended and a working one
left alone; and rehearse.sh from its first step. Standard library only; exits 0 when every case passes.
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

STUB_CLAUDE = r"""#!/bin/sh
# stands in for a session: a short stream on the model STUB_MODEL names; it logs its arguments
echo "$@" >> "$STUB_DIR/claude.args"
echo "{\"type\":\"system\",\"subtype\":\"init\",\"model\":\"${STUB_MODEL:-claude-sonnet-5-5}\"}"
echo '{"type":"assistant","message":{"id":"m1","model":"claude-sonnet-5-5","usage":{"input_tokens":1,"output_tokens":1},"content":[{"type":"text","text":"working"}]}}'
echo '{"type":"result","subtype":"success","num_turns":2,"result":"the stop","total_cost_usd":0.01}'
# a held session (STUB_HOLD seconds): a background gate keeps it open after its result;
# a working session (STUB_KEEP seconds): it goes on writing after its result
if [ -n "${STUB_HOLD:-}" ]; then
  "$STUB_DIR/fakegate" --watch --user-context c/h &
  echo $! > "$STUB_DIR/gate.pid"
  sleep "$STUB_HOLD"
fi
if [ -n "${STUB_KEEP:-}" ]; then
  i=0; while [ $i -lt "$STUB_KEEP" ]; do sleep 1; echo '{"type":"system","subtype":"keep"}'; i=$((i + 1)); done
  echo '{"type":"system","subtype":"last"}'
fi
"""


def setup(tmp):
    t = pathlib.Path(tmp)
    home, stub, qa, driver = t / "home", t / "stub", t / "qa", t / "driver"
    for d in (home, stub / "bin", qa, driver):
        d.mkdir(parents=True)
    for name in ("drive.sh", "held.py"):
        shutil.copy(HERE / name, driver / name)
    (stub / "bin" / "claude").write_text(STUB_CLAUDE)
    (stub / "fakegate").write_text("#!/bin/sh\nsleep 60\n")
    for p in (stub / "bin" / "claude", stub / "fakegate"):
        p.chmod(0o755)
    return home, stub, qa, driver


def drive(ctx, turn, prompt, **env_extra):
    home, stub, qa, driver = ctx
    p = driver / f"p{turn:02d}.md"
    p.write_text(prompt)
    env = {**os.environ, "HOME": str(home), "PATH": f"{stub / 'bin'}:{os.environ['PATH']}", "QA": str(qa),
           "SKILL_REPO": str(SKILL_REPO), "STUB_DIR": str(stub), "COMMUNITY": "qa_metab_lib_t", **env_extra}
    out = subprocess.run(["sh", str(driver / "drive.sh"), "analyze-t", str(turn), str(p)],
                         env=env, capture_output=True, text=True, timeout=180)
    return out.returncode, out.stdout + out.stderr


def run_dir(ctx):
    return ctx[3] / "runs/analyze-t"


def case_a_first_turn_keeps_its_files(tmp):
    """A first turn clears the skill's runs, leaving the rehearsal's marker, and the QA folder's project memory, creates the session
    on Sonnet with the allowed tools, and keeps its stream, prompt, reply and watcher verdict."""
    ctx = setup(tmp)
    home, stub, qa, _ = ctx
    (home / ".symposium-metabolomics/runs/old").mkdir(parents=True)
    mem = home / ".claude/projects" / str(qa).replace("/", "-") / "memory"
    mem.mkdir(parents=True)
    code, out = drive(ctx, 1, "Analyze this task.")
    run = run_dir(ctx)
    args = (stub / "claude.args").read_text()
    ok = (code == 0 and (run / "session-id").is_file() and "--session-id" in args and "claude-sonnet-5-5" in args
          and "NotebookEdit" in args and not (home / ".symposium-metabolomics/runs/old").exists()
          and (home / ".symposium-metabolomics/.rehearsal").is_file() and not mem.exists()
          and "the stop" in (run / "turn01.reply.md").read_text() and "clean" in (run / "turn01.watch").read_text()
          and (run / "turn01.prompt.md").read_text() == "Analyze this task.")
    return ok, f"exit {code}; args {args.strip()[:200]}; {out[-200:]}"


def case_a_later_turn_resumes_the_session(tmp):
    ctx = setup(tmp)
    drive(ctx, 1, "Analyze this task.")
    code, out = drive(ctx, 2, "Continue.")
    sid = (run_dir(ctx) / "session-id").read_text().strip()
    last = (ctx[1] / "claude.args").read_text().strip().splitlines()[-1]
    return code == 0 and f"--resume {sid}" in last, f"exit {code}; {last[:160]}"


def case_the_approval_turn_sets_the_flag(tmp):
    ctx = setup(tmp)
    drive(ctx, 1, "Analyze this task.")
    before = (run_dir(ctx) / "approved").exists()
    drive(ctx, 2, "I approve the draft. Approve and publish.")
    return not before and (run_dir(ctx) / "approved").exists(), f"before {before}"


def case_the_wrong_model_trips_the_watcher(tmp):
    ctx = setup(tmp)
    code, out = drive(ctx, 1, "Analyze this task.", STUB_MODEL="claude-opus-5-5")
    run = run_dir(ctx)
    abort = (run / "turn01.abort").read_text() if (run / "turn01.abort").is_file() else ""
    return "model" in abort and "model" in (run / "turn01.stderr").read_text(), f"abort {abort.strip()}"


def gate_alive(stub):
    try:
        os.kill(int((stub / "gate.pid").read_text()), 0)
        return True
    except (OSError, ValueError):
        return False


def case_a_held_session_is_ended(tmp):
    """A session that writes its result and stays open, a background gate holding it, is ended after
    the idle time and its gate stopped."""
    ctx = setup(tmp)
    t0 = time.time()
    code, out = drive(ctx, 1, "Analyze this task.", STUB_HOLD="60", HELD_IDLE="2")
    took = time.time() - t0
    ok = took < 40 and not gate_alive(ctx[1]) and (run_dir(ctx) / "turn01.reply.md").is_file()
    return ok, f"exit {code}; {took:.0f}s; gate alive {gate_alive(ctx[1])}"


def case_a_working_session_is_left_alone(tmp):
    ctx = setup(tmp)
    code, out = drive(ctx, 1, "Analyze this task.", STUB_KEEP="6", HELD_IDLE="3")
    stream = (run_dir(ctx) / "turn01.jsonl").read_text()
    return code == 0 and '"last"' in stream, f"exit {code}; last written {'last' in stream}"


def case_the_prompts_and_answers_are_here(tmp):
    """The prompts and answers REHEARSAL.md links are in this folder."""
    reh = (SKILL_REPO / "REHEARSAL.md").read_text(encoding="utf-8")
    names = ["prompt.txt", "prompt-interpret.txt", "prompt-query.txt", "prompt-query-2.txt", "answers.md"]
    missing = [n for n in names if not (HERE / n).is_file() or f"(rehearsal/driver/{n})" not in reh]
    return not missing, missing or "present and linked"


def case_each_turn_copies_the_run_folder(tmp):
    """After a turn, the run folder's JSON files and report PDFs are copied to runs/<run>/rundir,
    and nothing else; the first turn writes the session's start, in UTC, to `since`."""
    ctx = setup(tmp)
    home = ctx[0]
    # the stub session leaves a run folder, as the skill's `run start` would
    stub_claude = ctx[1] / "bin/claude"
    stub_claude.write_text(stub_claude.read_text() + (
        'r="$HOME/.symposium-metabolomics/runs/x_20261201T000000Z"; mkdir -p "$r"\n'
        'echo "{}" > "$r/run.json"; echo "{}" > "$r/publishing.json"; echo pdf > "$r/x_analysis.pdf"\n'
        'echo big > "$r/aligned_features.csv"\n'))
    code, out = drive(ctx, 1, "Analyze this task.")
    rd = run_dir(ctx) / "rundir"
    names = sorted(p.name for p in rd.iterdir()) if rd.is_dir() else []
    since = (run_dir(ctx) / "since").read_text().strip() if (run_dir(ctx) / "since").is_file() else ""
    import re
    ok = (names == ["publishing.json", "run.json", "x_analysis.pdf"]
          and re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ", since) is not None)
    return ok, f"exit {code}; rundir {names}; since {since!r}; {out[-200:]}"


STUB_SYMPOSIUM = r"""#!/bin/sh
# stands in for Symposium: `data get <loc> --out <file>` writes the location into the file;
# `use` lists the server-level user and any community founded; bootstrap and setup succeed
echo "$@" >> "$STUB_DIR/symposium.args"
case $1 in
  data) printf '%s' "$3" > "$5" ;;
  use) printf '{"sessions": [{"handle": "qametabroot", "server_level": true}'
       [ -f "$STUB_DIR/founded" ] && printf ', {"user_context": "%s/qa_member"}' "$(cat "$STUB_DIR/founded")"
       echo ']}' ;;
  bootstrap) python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["community"])' "$3" > "$STUB_DIR/founded" ;;
esac
"""


def stub_symposium(stub):
    p = stub / "symposium"
    p.write_text(STUB_SYMPOSIUM)
    p.chmod(0o755)
    return p


def case_fetch_files_saves_each_cited_file(tmp):
    """fetch_files.py fetches each file-store Content as <artifact>.<content> and nothing else."""
    t = pathlib.Path(tmp)
    rec, out, stub = t / "record", t / "files", t / "stub"
    for d in (rec, stub):
        d.mkdir()
    (rec / "a_v1.json").write_text(json.dumps({"artifact": {"name": "a_v1"}, "objects": [
        {"type": "Content", "name": "code_download", "location": "symposium-data:u1@v1"},
        {"type": "Content", "name": "download", "location": "https://gnps2.org/x"}]}))
    sym = stub_symposium(stub)
    r = subprocess.run([sys.executable, str(HERE / "fetch_files.py"), "--record", str(rec), "--out", str(out),
                        "--user-context", "c/qa_member"], env={**os.environ, "SYMPOSIUM": str(sym), "STUB_DIR": str(stub)},
                       capture_output=True, text=True)
    names = sorted(p.name for p in out.iterdir())
    ok = (r.returncode == 0 and names == ["a_v1.code_download"]
          and (out / "a_v1.code_download").read_text() == "symposium-data:u1@v1")
    return ok, f"exit {r.returncode}; {names}; {r.stdout[-200:]}"


STUB_ANSWER = r"""#!/bin/sh
# stands in for the answering agent: the prompt it was given is kept; it replies as STUB_REPLY says
cat > "$STUB_DIR/answer.prompt"
python3 -c 'import json,os; print(json.dumps({"result": os.environ["STUB_REPLY"], "total_cost_usd": 0.02}))'
"""


def case_answer_drafts_the_reply_from_the_answers(tmp):
    """answer.py gives the agent the reply without drive.sh's closing line, the answers file and the
    run's facts, in an empty folder, with the rule to answer only the stop asked; it writes the
    answer, or nothing when the run is done, and returns each unlisted question."""
    t = pathlib.Path(tmp)
    stub = t / "stub"
    stub.mkdir()
    agent = stub / "agent"
    agent.write_text(STUB_ANSWER)
    agent.chmod(0o755)
    reply = t / "turn02.reply.md"
    reply.write_text("1. Which blank filter?\n\n[turns: 3 duration_s: 9 cost_usd: 0.5 error: False ]\n")
    results = []
    for said in ('Here you go: {"done": false, "keys": ["A8"], "answer": "Solvent blanks, ratio 5.", "unlisted": ["the palette"]}',
                 '{"done": true, "keys": [], "answer": "", "unlisted": []}'):
        out = t / f"p{len(results)}.md"
        r = subprocess.run([sys.executable, str(HERE / "answer.py"), "--reply", str(reply), "--kind", "analyze",
                            "--context", "Library community: qa_metab_lib_t.", "--out", str(out)],
                           env={**os.environ, "ANSWER_CMD": str(agent), "STUB_DIR": str(stub), "STUB_REPLY": said},
                           capture_output=True, text=True)
        results.append((r.returncode, json.loads(r.stdout or "{}"), out.read_text() if out.is_file() else None))
    prompt = (stub / "answer.prompt").read_text()
    ok = (results[0][0] == 0 and results[0][1]["keys"] == ["A8"] and results[0][2] == "Solvent blanks, ratio 5.\n"
          and results[0][1]["unlisted"] == ["the palette"] and "Answer only what the last message asks" in prompt
          and results[1][1]["done"] is True and results[1][2] is None
          and "Which blank filter?" in prompt and "[turns:" not in prompt and "qa_metab_lib_t" in prompt
          and "| A8 |" in prompt and "Approve and publish" in prompt)
    return ok, f"{results}"


STUB_SESSION = r"""#!/bin/sh
# stands in for the session under test: a stop on the first turn, the closing report on the next
echo "$@" >> "$STUB_DIR/claude.args"
n=$(cat "$STUB_DIR/turns" 2>/dev/null || echo 0); n=$((n + 1)); echo $n > "$STUB_DIR/turns"
if [ $n = 1 ]; then said='1. Which blank filter?'; else said='The report.\n\nReport file: /x/r.pdf'; fi
echo '{"type":"system","subtype":"init","model":"claude-sonnet-5-5"}'
printf '{"type":"result","subtype":"success","num_turns":2,"result":"%s","total_cost_usd":%s}\n' "$said" "$n"
"""

STUB_STOPS = r"""#!/bin/sh
# stands in for a session that stops at a question on every turn and never closes
echo '{"type":"system","subtype":"init","model":"claude-sonnet-5-5"}'
echo '{"type":"result","subtype":"success","num_turns":1,"result":"1. Which blank filter?","total_cost_usd":0.1}'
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


def rehearse(t, session=STUB_SESSION, replies=(), ctrl_c=False, **env_extra):
    """rehearse.sh, from its first step, under a temporary home, with stand-ins for the session, the
    relay, the container runtime, curl and Symposium, and the skill's real `make deploy-local`; the
    QA folder's Python environment stands in place. With `ctrl_c`, Ctrl-C once the session has
    started its gate."""
    home, stub = t / "home", t / "stub"
    (home / ".claude/skills/symposium/reference").mkdir(parents=True, exist_ok=True)
    (home / ".claude/skills/symposium/reference/RUNS.md").write_text("# Runs\n")
    (stub / "bin").mkdir(parents=True, exist_ok=True)
    (t / "qa/.venv/bin").mkdir(parents=True, exist_ok=True)
    for path, body in (("bin/claude", session), ("bin/docker", "#!/bin/sh\nexit 0\n"), ("bin/curl", "#!/bin/sh\necho 206\n"),
                       ("gate", STUB_GATE), ("agent", STUB_RELAY), ("../qa/.venv/bin/python", "#!/bin/sh\n")):
        (stub / path).write_text(body)
        (stub / path).chmod(0o755)
    sym = stub_symposium(stub)
    driver = t / "driver"
    if not driver.exists():
        shutil.copytree(HERE, driver, ignore=shutil.ignore_patterns("runs", "__pycache__"))
    env = {**os.environ, "HOME": str(home), "PATH": f"{stub / 'bin'}:{os.environ['PATH']}", "QA": str(t / "qa"),
           "SKILL_REPO": str(SKILL_REPO), "STUB_DIR": str(stub), "SYMPOSIUM": str(sym), "HELD_IDLE": "2",
           "RECORDS": str(t / "records"), "ANSWER_CMD": str(stub / "agent"),
           **{f"STUB_REPLY_{i}": json.dumps(r) for i, r in enumerate(replies, 1)}, **env_extra}
    proc = subprocess.Popen(["bash", str(driver / "rehearse.sh")], env=env, stdin=subprocess.DEVNULL,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, start_new_session=True)
    if ctrl_c:
        until = time.time() + 120
        while not (stub / "gate.pid").is_file() and time.time() < until:
            time.sleep(0.5)
        time.sleep(1)
        os.killpg(proc.pid, signal.SIGINT)
    out, _ = proc.communicate(timeout=900)
    r = driver / "runs/rehearsal"
    return proc.returncode, (r / "log").read_text() if (r / "log").is_file() else out, r


STUB_RELAY = r"""#!/bin/sh
# stands in for the relay's agent: its nth call answers with STUB_REPLY_<n>, or the last one given
cat > "$STUB_DIR/answer.prompt"
n=$(cat "$STUB_DIR/relays" 2>/dev/null || echo 0); n=$((n + 1)); echo $n > "$STUB_DIR/relays"
python3 -c 'import json,os,sys
n = int(sys.argv[1])
while n > 1 and "STUB_REPLY_%d" % n not in os.environ: n -= 1
print(json.dumps({"result": os.environ["STUB_REPLY_%d" % n], "total_cost_usd": 0.02}))' $n
"""


def case_rehearse_runs_from_the_first_step(tmp):
    """With no input, rehearse.sh cleans the previous rehearsal's folder and the skill's run folders
    (leaving its marker), checks what it needs, installs the skill and its inputs in the QA folder,
    founds the library, and runs analyze: the first prompt filled in and printed as sent, the stop
    relayed as the next turn with the rows used and each UNLISTED question, the run closed on its
    `Report file:` line. The analysis check fails on the stand-in's empty record, which ends the
    rehearsal: the FAILED summary, with the cost and the UNLISTED question, exit 1. The driver's other
    runs/ folders stay."""
    t = pathlib.Path(tmp)
    driver = t / "driver"
    shutil.copytree(HERE, driver, ignore=shutil.ignore_patterns("runs", "__pycache__"))
    (driver / "runs/rehearsal").mkdir(parents=True)
    (driver / "runs/rehearsal/old").write_text("the previous rehearsal")
    (driver / "runs/analyze-i9").mkdir()
    (t / "home/.symposium-metabolomics/runs/x").mkdir(parents=True)
    (t / "home/.symposium-metabolomics/.rehearsal").write_text("")
    code, log, r = rehearse(t, replies=({"done": False, "keys": ["A8"], "answer": "Solvent blanks, ratio 5.",
                                         "unlisted": ["the colour of the figures"]},))
    run = next(r.glob("analyze-r*"), r / "none")
    first = (run / "turn01.prompt.md").read_text() if (run / "turn01.prompt.md").is_file() else ""
    second = (run / "turn02.prompt.md").read_text() if (run / "turn02.prompt.md").is_file() else ""
    home = t / "home/.symposium-metabolomics"
    inputs = sorted(p.name for p in (t / "qa/input").iterdir()) if (t / "qa/input").is_dir() else []
    ok = (code == 1 and not (r / "old").exists() and (driver / "runs/analyze-i9").is_dir()
          and (home / ".rehearsal").is_file() and (t / "qa/.claude/skills/symposium-metabolomics/SKILL.md").is_file()
          and len(inputs) == 4 and "PASS  preflight" in log and "valid community names" in log and "PASS  deploy" in log and "founded qa_mlib_r" in log
          and "qa_mlib_r" in first and "/qa/input/gnps_metadata" in first and "<" not in first
          and second == "Solvent blanks, ratio 5.\n" and "| Solvent blanks, ratio 5." in log
          and "answers.md rows used: A8" in log and "UNLISTED: the colour of the figures" in log
          and "Report file: /x/r.pdf" in log and "FAILED at check_analyze" in log and "Total cost: $2.02" in log
          and log.rstrip().endswith("after turn 1: the colour of the figures"))
    return ok, f"exit {code}; second {second!r}; {log[-900:]}"


def case_rehearse_fails_at_the_turn_limit(tmp):
    """A run that reaches its turn limit without finishing ends the rehearsal: FAILED, exit 1."""
    t = pathlib.Path(tmp)
    code, log, r = rehearse(t, STUB_STOPS, replies=({"done": False, "keys": ["A8"], "answer": "Go on.", "unlisted": []},))
    ok = code == 1 and "FAILED at analyze: analyze-r" in log and "turn limit, 12 turns" in log
    return ok, f"exit {code}; {log[-400:]}"


def case_rehearse_stops_on_ctrl_c(tmp):
    """Ctrl-C stops the session under test and the gate it started, prints the summary and exits 130."""
    t = pathlib.Path(tmp)
    code, log, r = rehearse(t, STUB_WORKING, ctrl_c=True)
    gate_pid = (t / "stub/gate.pid").read_text().strip() if (t / "stub/gate.pid").is_file() else ""
    time.sleep(1)
    alive = bool(gate_pid) and subprocess.run(["kill", "-0", gate_pid], capture_output=True).returncode == 0
    if alive:
        subprocess.run(["kill", gate_pid])
    ok = code == 130 and "STOPPED at analyze (Ctrl-C)" in log and bool(gate_pid) and not alive
    return ok, f"exit {code}; gate {gate_pid} alive {alive}; {log[-400:]}"


def case_rehearse_keeps_a_users_runs_and_refuses_a_machine_wide_copy(tmp):
    """Preflight fails where ~/.symposium-metabolomics holds files without the rehearsal's marker (a
    user's own runs, which the rehearsal would delete) and where the skill is installed
    machine-wide (that copy would be loaded in place of the QA folder's fresh build); nothing is
    deleted."""
    t = pathlib.Path(tmp)
    (t / "home/.symposium-metabolomics/runs/mine").mkdir(parents=True)
    (t / "home/.claude/skills/symposium-metabolomics").mkdir(parents=True)
    code, log, r = rehearse(t)
    ok = (code == 1 and "FAIL  symposium-metabolomics NOT installed machine-wide" in log
          and "FAIL  " + str(t / "home/.symposium-metabolomics") + " holds only a rehearsal's files" in log
          and "FAILED at preflight" in log and (t / "home/.symposium-metabolomics/runs/mine").is_dir())
    return ok, f"exit {code}; {log[-500:]}"


def case_rehearse_takes_no_arguments(tmp):
    t = pathlib.Path(tmp)
    driver = t / "driver"
    shutil.copytree(HERE, driver, ignore=shutil.ignore_patterns("runs", "__pycache__"))
    bad = subprocess.run(["bash", str(driver / "rehearse.sh"), "r1"], capture_output=True, text=True)
    hlp = subprocess.run(["bash", str(driver / "rehearse.sh"), "--help"], capture_output=True, text=True)
    ok = (bad.returncode == 2 and "takes no arguments" in bad.stderr and hlp.returncode == 0
          and "Ctrl-C stops" in hlp.stdout and "set -u" not in hlp.stdout and not (driver / "runs").exists())
    return ok, f"{bad.returncode} {bad.stderr!r}; {hlp.returncode} {hlp.stdout[-200:]!r}"


CASES = [
    ("a first turn keeps its files, on Sonnet, from a clean state", case_a_first_turn_keeps_its_files),
    ("a later turn resumes the session", case_a_later_turn_resumes_the_session),
    ("the approval turn sets the approved flag", case_the_approval_turn_sets_the_flag),
    ("the wrong model trips the watcher", case_the_wrong_model_trips_the_watcher),
    ("a held session is ended after its result, its gate stopped", case_a_held_session_is_ended),
    ("a working session is left alone", case_a_working_session_is_left_alone),
    ("the prompts and answers REHEARSAL.md links are here", case_the_prompts_and_answers_are_here),
    ("each turn copies the run folder and the first records its start", case_each_turn_copies_the_run_folder),
    ("fetch_files.py saves each cited file as <artifact>.<content>", case_fetch_files_saves_each_cited_file),
    ("answer.py drafts the reply from the answers, or says the run is done", case_answer_drafts_the_reply_from_the_answers),
    ("rehearse.sh runs from its first step, unattended: cleans, installs, founds, relays, and ends on a failing check", case_rehearse_runs_from_the_first_step),
    ("rehearse.sh fails a run at its turn limit", case_rehearse_fails_at_the_turn_limit),
    ("rehearse.sh stops on Ctrl-C, its session and gate with it", case_rehearse_stops_on_ctrl_c),
    ("rehearse.sh keeps a user's own runs and refuses a machine-wide copy", case_rehearse_keeps_a_users_runs_and_refuses_a_machine_wide_copy),
    ("rehearse.sh takes no arguments", case_rehearse_takes_no_arguments),
]


def main():
    passed = 0
    for name, case in CASES:
        with tempfile.TemporaryDirectory() as tmp:
            try:
                ok, detail = case(tmp)
            except Exception as e:  # a case that crashes has failed
                ok, detail = False, f"{type(e).__name__}: {e}"
        passed += bool(ok)
        print(f"  [{'ok ' if ok else 'BAD'}] {name}" + ("" if ok else f": {detail}"))
    print(f"\n  drive: {passed}/{len(CASES)}")
    sys.exit(0 if passed == len(CASES) else 1)


if __name__ == "__main__":
    main()
