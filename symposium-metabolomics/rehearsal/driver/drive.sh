#!/bin/sh
# Drive one turn of a headless session under test. The session runs in the QA folder ($QA);
# everything the driver keeps (answers, prompts, logs) stays here, out of the session's sight.
#   ./drive.sh <run-name> <turn-number> <prompt-file>
# Every turn runs on the model MODEL names (default claude-sonnet-5-5), whatever the user's default is.
# First turn clears ~/.symposium-metabolomics, leaving its .rehearsal marker, and creates the session;
# later turns resume it. RUNS is where the runs are kept (default runs/ beside this script).
# A watcher follows each turn and stops the session at a hard stop (rehearsal/watch.py: memory,
# the run's spend, publishing into a community the rehearsal did not create), with its process
# group and anything running from the run folders or the QA folder; the reason is in
# turnNN.abort and turnNN.watch. MAX_USD is what is left of the run's budget, as the watcher
# estimates spend (about half the real figure). Each turn's full event stream is kept
# in runs/<run-name>/turnNN.jsonl and its final reply in runs/<run-name>/turnNN.reply.md.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
# this folder is rehearsal/driver/ in the skill; the session may not read the repository it sits in
# (integrity.py checks that it did not)
skill_repo=${SKILL_REPO:-$(cd "$here/../.." && pwd)}
qa=${QA:-$HOME/dev/qa-metabolomics}
run=$1; n=$(printf '%02d' "$2"); prompt=$(cd "$(dirname "$3")" && pwd)/$(basename "$3")
dir=${RUNS:-$here/runs}/$run; mkdir -p "$dir"
cd "$qa"
if [ -f "$dir/session-id" ]; then
  set -- --resume "$(cat "$dir/session-id")"
else
  # a new run starts from no skill state: a session that finds an earlier run's folder reads it,
  # and the earlier answers with it. The skill's own Python environment, runtime/, and its build
  # lock stay: they hold no run's state
  mkdir -p "$HOME/.symposium-metabolomics" &&
    find "$HOME/.symposium-metabolomics" -mindepth 1 -maxdepth 1 ! -name runtime ! -name runtime.lock -exec rm -rf {} +
  # the marker says this folder holds only a rehearsal's files, so the next rehearsal may clean it
  mkdir -p "$HOME/.symposium-metabolomics" && : > "$HOME/.symposium-metabolomics/.rehearsal"
  # and Claude Code's project memory for the QA folder: a session may leave a note there that the
  # next session in that folder reads
  rm -rf "$HOME/.claude/projects/$(printf '%s' "$qa" | tr '/' '-')/memory"
  uuidgen | tr 'A-Z' 'a-z' > "$dir/session-id"
  # the session's start, in UTC: check_query.py reads what was published after it
  date -u +%Y-%m-%dT%H:%M:%SZ > "$dir/since"
  set -- --session-id "$(cat "$dir/session-id")"
fi
# a turn has ended only when its process has: a session waiting on its own background work stays
# alive after its reply and carries on when that work finishes. Never start a turn beside it.
if [ -f "$dir/session-id" ] && pgrep -f "claude -p .*$(cat "$dir/session-id")" >/dev/null; then
  echo "refusing: a turn of this session is still running" >&2; exit 3
fi
cp "$prompt" "$dir/turn$n.prompt.md"
model=${MODEL:-claude-sonnet-5-5}
# the approval to publish is a turn of its own; from it on, publishing is expected. The flag is
# written once, so its time is the first approval's, which the publish-timing check reads
grep -qi 'approve and publish' "$prompt" && [ ! -e "$dir/approved" ] && touch "$dir/approved"
# the rehearsal run's session leads a process group of its own, so the watcher can stop it whole
# BACKGROUND_WAIT_CEILING_MS (rehearse.sh): how long the turn waits for its background work after its
# reply, passed under the one name Claude Code reads it by
python3 -c 'import os,sys; os.setpgrp(); os.execvp(sys.argv[1], sys.argv[1:])' \
  claude -p "$@" --model "$model" --allowedTools Bash Read Write Edit Glob Grep WebSearch WebFetch Skill ToolSearch NotebookEdit --permission-mode acceptEdits --output-format stream-json --verbose --settings "{\"env\":{\"CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS\":\"$BACKGROUND_WAIT_CEILING_MS\"}}" < "$prompt" > "$dir/turn$n.jsonl" 2> "$dir/turn$n.stderr" &
cpid=$!  # also the session's process group
# what a stop also ends, wherever it runs: the skill's run folders and the QA folder. It is passed
# in the environment, not on the command line, so the watcher never matches itself.
sweep_match="$HOME/.symposium-metabolomics/runs/,$qa"
# the watcher stops the rehearsal run's session at a hard stop, and is the sole idle stop
# (rehearsal/watch.py); COMMUNITY names the communities this rehearsal created, comma-separated;
# IDLE_MINUTES is how long the session's stream may be silent before the rehearsal run is hung
# (no result yet) or its turn ended (result written), with every process it left running
SWEEP_MATCH=$sweep_match python3 -I "${WATCH:-$skill_repo/rehearsal/watch.py}" \
  --events "$dir/turn$n.jsonl" --pid "$cpid" --community "${COMMUNITY:?set COMMUNITY}" \
  --abort-file "$dir/turn$n.abort" --max-usd "${MAX_USD:-10}" --idle-minutes "${IDLE_MINUTES:-30}" \
  --pgid "$cpid" > "$dir/turn$n.watch" 2>&1 &
wpid=$!
wait "$cpid" || echo "exit $?" >> "$dir/turn$n.stderr"
wait "$wpid" 2>/dev/null || true
[ -f "$dir/turn$n.abort" ] && cat "$dir/turn$n.abort" >> "$dir/turn$n.stderr"
# the run's folder files (run.json, publishing.json, the goal-chooser files, the report PDFs, and
# interpret's scan tables and records, which I7 checks), copied after every turn: the next
# session's first turn clears ~/.symposium-metabolomics
for r in "$HOME"/.symposium-metabolomics/runs/*/; do
  [ -d "$r" ] || continue
  mkdir -p "$dir/rundir"
  for f in "$r"*.json "$r"*.pdf "$r"patterns.csv "$r"pattern_members.csv "$r"class_levels.csv "$r"study_search.csv; do
    [ -f "$f" ] && cp "$f" "$dir/rundir/"
  done
done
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
