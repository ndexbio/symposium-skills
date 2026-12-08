#!/bin/sh
# Drive one turn of a headless session under test for the evaluate-hypothesis rehearsal. The
# session runs in the QA folder ($QA, default ~/dev/qa-evaluate-hypothesis); everything the driver
# keeps (answers, prompts, logs) stays here, out of the session's sight.
#   ./drive.sh <run-name> <turn-number> <prompt-file>
# Every turn runs on the model MODEL names (default claude-sonnet-5-5).
# KIND is `eval` (default), a run of this skill, or `corpus`, a run of the curation skill that builds
# the corpus an evaluation reads. The first turn clears ~/.symposium-evaluate-hypothesis,
# ~/.symposium-curate-data (leaving each one's .rehearsal marker) and the QA folder's project memory,
# and creates the session; later turns resume it. RUNS is where the runs are kept (default runs/
# beside this script).
# This skill's watcher (rehearsal/watch.py) holds the rehearsal's hard stops over the turn: COMMUNITY
# names the one community the step may write in; SPENT is what the rehearsal had spent when the turn
# began, and CEILING its spend ceiling. Where a hard stop fires, its reason is in turnNN.stop and the
# driver exits 2; otherwise it exits 0. Nothing here judges the run: the checks run at the end of
# each step (rehearse.sh).
# After the turn the run's working files (run.json, publishing.json, the goal-chooser files, and the
# report run.json names, as report.md) are copied to runs/<run>/rundir, their times kept.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
qa=${QA:-$HOME/dev/qa-evaluate-hypothesis}
skill_repo=${SKILL_REPO:-$(cd "$here/../.." && pwd)}
kind=${KIND:-eval}
case "$kind" in eval) runs_home=$HOME/.symposium-evaluate-hypothesis ;;
  corpus) runs_home=$HOME/.symposium-curate-data ;;
  *) echo "KIND is eval or corpus, not $kind" >&2; exit 64 ;;
esac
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
  rm -rf "$HOME/.symposium-evaluate-hypothesis" "$HOME/.symposium-curate-data"
  # the marker says each folder holds only a rehearsal's files, so the next rehearsal may clean it
  for h in "$HOME/.symposium-evaluate-hypothesis" "$HOME/.symposium-curate-data"; do mkdir -p "$h" && : > "$h/.rehearsal"; done
  rm -rf "$HOME/.claude/projects/$(printf '%s' "$qa" | tr '/' '-')/memory"
  uuidgen | tr 'A-Z' 'a-z' > "$dir/session-id"
  set -- --session-id "$(cat "$dir/session-id")"
fi
# the prompt file's time is when the user's message was sent
cp "$prompt" "$dir/turn$n.prompt.md"
model=${MODEL:-claude-sonnet-5-5}
# BACKGROUND_WAIT_CEILING_MS (rehearse.sh): how long the turn waits for its background work after its
# reply, passed under the one name Claude Code reads it by
claude -p "$@" --model "$model" --allowedTools Bash Read Write Edit Glob Grep WebSearch WebFetch Skill ToolSearch Agent --permission-mode acceptEdits --output-format stream-json --verbose --settings "{\"env\":{\"CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS\":\"$BACKGROUND_WAIT_CEILING_MS\"}}" < "$prompt" > "$dir/turn$n.jsonl" 2> "$dir/turn$n.stderr" &
cpid=$!
python3 -I "$skill_repo/rehearsal/watch.py" --events "$dir/turn$n.jsonl" --pid "$cpid" \
  --community "${COMMUNITY:?set COMMUNITY}" --spent "${SPENT:?set SPENT}" --ceiling "${CEILING:?set CEILING}" \
  --ram-gb "${RAM_GB:-8}" --idle-minutes "${IDLE_MINUTES:-30}" --stop-file "$dir/turn$n.stop" \
  > "$dir/turn$n.watch" 2>&1 &
wpid=$!
# the session is waited for first, so it is reaped as it ends and the watcher sees it gone
wait "$cpid" || echo "exit $?" >> "$dir/turn$n.stderr"
wait "$wpid" || true
python3 -I - "$dir/turn$n.jsonl" > "$dir/turn$n.reply.md" <<'PY'
import json,sys
res=[]
for line in open(sys.argv[1],encoding='utf-8'):
    try: o=json.loads(line)
    except Exception: continue
    if o.get('type')=='result': res.append(o)
for r in res: print(r.get('result') or '', '\n\n[turns:', r.get('num_turns'), 'duration_s:', round((r.get('duration_ms') or 0)/1000), 'cost_usd:', r.get('total_cost_usd'), 'error:', r.get('is_error'), ']\n')
if not res: print('[no result event]')
PY
# the run's working files, the one run of the skill on the machine, their times kept
rm -rf "$dir/rundir"; mkdir -p "$dir/rundir"
src=$(ls -d "$runs_home/runs/"*/ 2>/dev/null | head -1 || true)
if [ -n "$src" ]; then
  cp -p "$src"run.json "$src"publishing.json "$src"goal_chooser.*.json "$dir/rundir/" 2>/dev/null || true
  report=$(python3 -I -c 'import json,sys; print(json.load(open(sys.argv[1])).get("report_file") or "")' "$src/run.json" 2>/dev/null || true)
  [ -n "$report" ] && cp -p "$report" "$dir/rundir/report.md" 2>/dev/null || true
fi
[ ! -f "$dir/turn$n.stop" ] || exit 2
exit 0
