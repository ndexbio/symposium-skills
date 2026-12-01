"""drive.sh and deploy.sh end to end, with a stand-in for the session.

    python3 test_drive.py

A stub `claude` writes a short event stream and logs the arguments it was given. Each case runs
drive.sh under a temporary home and checks what it leaves: the turn's files, the session created
and then resumed, the approval flag, the watcher's verdict, a held session ended and a working one
left alone; and deploy.sh's clean install. Standard library only; exits 0 when every case passes.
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
    """A first turn clears the skill's runs and the QA folder's project memory, creates the session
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
          and "NotebookEdit" in args and not (home / ".symposium-metabolomics").exists() and not mem.exists()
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


def case_deploy_installs_a_clean_build(tmp):
    """deploy.sh empties the QA skills folder and installs the skill from a fresh build."""
    qa = pathlib.Path(tmp) / "qa"
    (qa / ".claude/skills/stale").mkdir(parents=True)
    out = subprocess.run(["sh", str(HERE / "deploy.sh")], env={**os.environ, "QA": str(qa), "SKILL_REPO": str(SKILL_REPO),
                                                                "NO_VENV": "1"},
                         capture_output=True, text=True, timeout=300)
    names = sorted(p.name for p in (qa / ".claude/skills").iterdir())
    return out.returncode == 0 and names == ["symposium-metabolomics"], f"exit {out.returncode}; {names}; {out.stderr[-300:]}"


def case_the_prompts_and_answers_are_here(tmp):
    """The prompts and answers REHEARSAL.md links are in this folder."""
    reh = (SKILL_REPO / "REHEARSAL.md").read_text(encoding="utf-8")
    names = ["prompt.txt", "prompt-interpret.txt", "prompt-query.txt", "prompt-query-2.txt", "answers.md"]
    missing = [n for n in names if not (HERE / n).is_file() or f"(rehearsal/driver/{n})" not in reh]
    return not missing, missing or "present and linked"


CASES = [
    ("a first turn keeps its files, on Sonnet, from a clean state", case_a_first_turn_keeps_its_files),
    ("a later turn resumes the session", case_a_later_turn_resumes_the_session),
    ("the approval turn sets the approved flag", case_the_approval_turn_sets_the_flag),
    ("the wrong model trips the watcher", case_the_wrong_model_trips_the_watcher),
    ("a held session is ended after its result, its gate stopped", case_a_held_session_is_ended),
    ("a working session is left alone", case_a_working_session_is_left_alone),
    ("deploy.sh empties the QA skills folder and installs a fresh build", case_deploy_installs_a_clean_build),
    ("the prompts and answers REHEARSAL.md links are here", case_the_prompts_and_answers_are_here),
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
