#!/bin/sh
# Drive one turn of a headless symposium-curate-data session under test. The session runs in the
# QA folder ($QA, default ~/dev/qa-curate); everything the driver keeps (answers, prompts, logs)
# stays here, out of the session's sight.
#   ./drive.sh <run-name> <turn-number> <prompt-file>
# Every turn runs on the model MODEL names (default claude-sonnet-5-5).
# The first turn clears ~/.symposium-curate-data (leaving its .rehearsal marker) and the QA folder's
# project memory, and creates
# the session; later turns resume it. The skill's own watcher (rehearsal/watch.py) follows each
# turn and stops the session at its first tripwire; the reason is in turnNN.abort and turnNN.watch.
# RUNS is where the runs are kept (default runs/ beside this script).
# After each turn the run's folder is copied to runs/<run>/rundir, and the skill's check_run.py
# --partial checks the exact rows reached so far (turnNN.check); where one fails, or the watcher
# stopped the session, the driver exits 4, and where the record sync fails, 5; either way no
# further turn is to be sent.
# COMMUNITY names the communities the run may act in, comma-separated (the new community).
# MEMBER (default qa_member) is the member whose record copy is synced and read. SYMPOSIUM is the
# command that runs Symposium (default: the installed skill's main.py), for the record syncs and for
# check_run.py, which reads it from the environment. HYPOTHESIS (default
# hypothesis.txt, beside this script; hypothesis-ka.txt for the known-answer control) holds the
# hypothesis as the prompt gives it; the goal's text must be it word for word. KNOWN_ANSWER, set
# for the control, is the skill's rehearsal/known-answer.json, passed to check_run.py. SERVER_HANDLES
# (default qametabroot) names the server-level users the session may run as, to found a community.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
# a HYPOTHESIS given as a file name is the file beside this script
case "${HYPOTHESIS:-}" in ""|/*) ;; *) HYPOTHESIS="$here/$HYPOTHESIS" ;; esac
qa=${QA:-$HOME/dev/qa-curate}
skill_repo=${SKILL_REPO:-$(cd "$here/../.." && pwd)}
symposium=${SYMPOSIUM:-python3 $HOME/.claude/skills/symposium/scripts/main.py}
SYMPOSIUM=$symposium; export SYMPOSIUM
run=$1; turn=$2; n=$(printf '%02d' "$turn"); prompt=$(cd "$(dirname "$3")" && pwd)/$(basename "$3")
dir=${RUNS:-$here/runs}/$run; mkdir -p "$dir"
cd "$qa"
export PATH="$qa/.venv/bin:$PATH"
if [ -f "$dir/session-id" ]; then
  if pgrep -f "claude -p .*$(cat "$dir/session-id")" >/dev/null; then
    echo "refusing: a turn of this session is still running" >&2; exit 3
  fi
  set -- --resume "$(cat "$dir/session-id")"
else
  rm -rf "$HOME/.symposium-curate-data"
  # the marker says this folder holds only a rehearsal's files, so the next rehearsal may clean it
  mkdir -p "$HOME/.symposium-curate-data" && : > "$HOME/.symposium-curate-data/.rehearsal"
  rm -rf "$HOME/.claude/projects/$(printf '%s' "$qa" | tr '/' '-')/memory"
  uuidgen | tr 'A-Z' 'a-z' > "$dir/session-id"
  set -- --session-id "$(cat "$dir/session-id")"
fi
cp "$prompt" "$dir/turn$n.prompt.md"
model=${MODEL:-claude-sonnet-5-5}
# the approval of the review table is a turn of its own; from it on, publishing is expected
if grep -qi 'approve and publish' "$prompt"; then touch "$dir/approved"; echo "$turn" > "$dir/approved-turn"; fi
claude -p "$@" --model "$model" --allowedTools Bash Read Write Edit Glob Grep WebSearch WebFetch Skill ToolSearch Agent --permission-mode acceptEdits --output-format stream-json --verbose < "$prompt" > "$dir/turn$n.jsonl" 2> "$dir/turn$n.stderr" &
cpid=$!
python3 -I "$skill_repo/rehearsal/watch.py" \
  --events "$dir/turn$n.jsonl" --pid "$cpid" --model "$model" --community "${COMMUNITY:?set COMMUNITY}" \
  --approved "$dir/approved" --abort-file "$dir/turn$n.abort" \
  --server-handles "${SERVER_HANDLES:-qametabroot}" \
  --forbid "$here,$skill_repo,$HOME/.claude/plans" \
  --max-usd "${MAX_USD:-15}" --max-minutes "${MAX_MINUTES:-180}" > "$dir/turn$n.watch" 2>&1 &
wpid=$!
# a session that has written its result and then writes nothing for three minutes is held open by
# a background gate: held.py ends it and stops the gates it started, so the checks run
python3 -I "$here/held.py" --events "$dir/turn$n.jsonl" --pid "$cpid" --idle "${HELD_IDLE:-180}" \
  >> "$dir/turn$n.stderr" 2>&1 &
hpid=$!
wait "$cpid" || echo "exit $?" >> "$dir/turn$n.stderr"
kill "$hpid" 2>/dev/null || true
wait "$wpid" 2>/dev/null || true
[ -f "$dir/turn$n.abort" ] && cat "$dir/turn$n.abort" >> "$dir/turn$n.stderr"
python3 -I - "$dir/turn$n.jsonl" > "$dir/turn$n.reply.md" <<'PY'
import json,sys
res=None
for line in open(sys.argv[1],encoding='utf-8'):
    try: o=json.loads(line)
    except Exception: continue
    if o.get('type')=='result': res=o
if res: print(res.get('result') or '', '\n\n[turns:', res.get('num_turns'), 'duration_s:', round((res.get('duration_ms') or 0)/1000), 'cost_usd:', res.get('total_cost_usd'), 'error:', res.get('is_error'), ']')
else: print('[no result event]')
PY
# the run's folder, copied for the checks: the one run of this skill on the machine
rm -rf "$dir/rundir"; mkdir -p "$dir/rundir"
src=$(ls -d "$HOME/.symposium-curate-data/runs/"*/ 2>/dev/null | head -1 || true)
[ -n "$src" ] && cp "$src"run.json "$src"publishing.json "$src"goal_chooser.*.json "$dir/rundir/" 2>/dev/null || true
# the exact rows reached so far
community=${COMMUNITY%%,*}
member=${MEMBER:-qa_member}
record="$HOME/.symposium/member/$community/$member/record"
# the member's copy of the record, brought up to date before it is read; before the community
# exists there is nothing to sync, and the record rows are not reached
if [ -d "$HOME/.symposium/member/$community/$member" ]; then
  # shellcheck disable=SC2086
  if ! $symposium sync --user-context "$community/$member" > "$dir/turn$n.sync" 2>&1; then
    # the record rows would read a stale copy: stop, and triage the sync
    echo "turn $n: the record sync failed — stop the run ($dir/turn$n.sync)"; exit 5
  fi
fi
events=""; for f in "$dir"/turn*.jsonl; do events="$events --events $f"; done
approved=""; [ -f "$dir/approved-turn" ] && approved="--approved-turn $(cat "$dir/approved-turn")"
hypothesis=${HYPOTHESIS:-$here/hypothesis.txt}
known=""; [ -n "${KNOWN_ANSWER:-}" ] && known="--known-answer $KNOWN_ANSWER"
# shellcheck disable=SC2086
# a session the watcher stopped has failed, whatever the rows reached say
if [ -f "$dir/turn$n.abort" ]; then
  echo "turn $n: the watcher stopped the session — stop the run ($dir/turn$n.abort)"; exit 4
fi
if python3 -I "$skill_repo/rehearsal/check_run.py" $events --run-dir "$dir/rundir" --record "$record" \
    --hypothesis "$hypothesis" $approved $known --partial > "$dir/turn$n.check" 2>&1; then
  echo "turn $n: rows reached so far pass ($dir/turn$n.check)"
else
  echo "turn $n: a row failed — stop the run ($dir/turn$n.check)"; exit 4
fi
