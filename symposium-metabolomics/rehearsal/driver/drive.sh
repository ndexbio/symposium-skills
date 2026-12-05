#!/bin/sh
# Drive one turn of a headless session under test. The session runs in the QA folder ($QA);
# everything the driver keeps (answers, prompts, logs) stays here, out of the session's sight.
#   ./drive.sh <run-name> <turn-number> <prompt-file>
# Every turn runs on the model MODEL names (default claude-sonnet-5-5), whatever the user's default is.
# First turn clears ~/.symposium-metabolomics, leaving its .rehearsal marker, and creates the session;
# later turns resume it. RUNS is where the runs are kept (default runs/ beside this script).
# A watcher follows each turn and stops the session at the first tripwire, with its process group
# and anything running from the run folders or the QA folder; the reason is in
# turnNN.abort and turnNN.watch. Each turn's full event stream is kept
# in runs/<run-name>/turnNN.jsonl and its final reply in runs/<run-name>/turnNN.reply.md.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
# this folder is rehearsal/driver/ in the skill; the session may not read the repository it sits in
skill_repo=${SKILL_REPO:-$(cd "$here/../.." && pwd)}
repo=$(cd "$skill_repo/.." && pwd)
qa=${QA:-$HOME/dev/qa-metabolomics}
run=$1; n=$(printf '%02d' "$2"); prompt=$(cd "$(dirname "$3")" && pwd)/$(basename "$3")
case $run in interpret*) max_minutes=${MAX_MINUTES:-180} ;; *) max_minutes=${MAX_MINUTES:-90} ;; esac
dir=${RUNS:-$here/runs}/$run; mkdir -p "$dir"
cd "$qa"
export PATH="$qa/.venv/bin:$PATH"
if [ -f "$dir/session-id" ]; then
  set -- --resume "$(cat "$dir/session-id")"
else
  # a new run starts from no skill state: a session that finds an earlier run's folder reads it,
  # and the earlier answers with it
  rm -rf "$HOME/.symposium-metabolomics"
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
# the session leads a process group of its own, so the watcher and held.py can stop it whole
python3 -c 'import os,sys; os.setpgrp(); os.execvp(sys.argv[1], sys.argv[1:])' \
  claude -p "$@" --model "$model" --allowedTools Bash Read Write Edit Glob Grep WebSearch WebFetch Skill ToolSearch NotebookEdit --permission-mode acceptEdits --output-format stream-json --verbose < "$prompt" > "$dir/turn$n.jsonl" 2> "$dir/turn$n.stderr" &
cpid=$!  # also the session's process group
# what a stop also ends, wherever it runs: the skill's run folders and the QA folder. It is passed
# in the environment, not on the command line, so the watcher and held.py never match each other.
sweep_match="$HOME/.symposium-metabolomics/runs/,$qa"
# the watcher stops the session at the first tripwire (rehearsal/watch.py); COMMUNITY names the
# communities this run may act in, comma-separated; READ_ONLY those it may only read (the
# library, for interpret into another community; unset when interpret publishes into the library)
SWEEP_MATCH=$sweep_match python3 -I "${WATCH:-$skill_repo/rehearsal/watch.py}" \
  --events "$dir/turn$n.jsonl" --pid "$cpid" --model "$model" --community "${COMMUNITY:?set COMMUNITY}" \
  --approved "$dir/approved" --read-only "${READ_ONLY:-}" --abort-file "$dir/turn$n.abort" \
  --forbid "$here,$repo,$HOME/.claude/plans" \
  --max-usd "${MAX_USD:-10}" --max-minutes "$max_minutes" \
  --pgid "$cpid" > "$dir/turn$n.watch" 2>&1 &
wpid=$!
# a session that has written its result and then writes nothing for three minutes is held open by
# a background gate: held.py ends it and stops the gates it started, so the turn closes
SWEEP_MATCH=$sweep_match python3 -I "$here/held.py" --events "$dir/turn$n.jsonl" --pid "$cpid" --idle "${HELD_IDLE:-180}" \
  --pgid "$cpid" \
  >> "$dir/turn$n.stderr" 2>&1 &
hpid=$!
wait "$cpid" || echo "exit $?" >> "$dir/turn$n.stderr"
kill "$hpid" 2>/dev/null || true
wait "$wpid" 2>/dev/null || true
[ -f "$dir/turn$n.abort" ] && cat "$dir/turn$n.abort" >> "$dir/turn$n.stderr"
# the run's folder files (run.json, publishing.json, the goal-chooser files, the report PDFs),
# copied after every turn: the next session's first turn clears ~/.symposium-metabolomics
for r in "$HOME"/.symposium-metabolomics/runs/*/; do
  [ -d "$r" ] || continue
  mkdir -p "$dir/rundir"
  for f in "$r"*.json "$r"*.pdf; do [ -f "$f" ] && cp "$f" "$dir/rundir/"; done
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
