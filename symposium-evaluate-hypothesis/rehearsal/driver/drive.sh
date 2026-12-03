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
# beside this script). This skill's watcher (rehearsal/watch.py) follows each turn and stops the session at
# its first tripwire; the reason is in turnNN.abort and turnNN.watch. After each turn the run's
# folder is copied to runs/<run>/rundir, every member's copy of each COMMUNITY record is synced, and
# this skill's check_run.py --partial checks the exact rows reached so far (turnNN.check); where one
# fails, or the watcher stopped the session, the driver exits 4, and where a record sync fails, 5;
# either way no further turn is to be sent.
# COMMUNITY names the communities the run may act in, comma-separated, its own first: for an
# evaluation, the eval community, then the corpus community it reads. READ_ONLY names the
# communities it may only read (for an evaluation, the corpus community). MEMBER is the member
# whose record copy is read (default `lead` for an evaluation, `qa_member` for a corpus run).
# SYMPOSIUM is the command that runs Symposium (default: the installed skill's main.py), for the
# record syncs and for check_run.py, which reads it from the environment.
# HYPOTHESIS (default hypothesis.txt, beside this script; hypothesis-ka.txt for the control) holds
# the hypothesis as the prompt gives it; the goal's text must be it word for word. KNOWN_ANSWER, set
# for the control, is this skill's rehearsal/known-answer.json, passed to check_run.py.
# STOPPED_AT_SIMILAR, set for a run the user stops at the similar-evaluation stop, is passed to
# check_run.py. SERVER_HANDLES (default qametabroot) names the server-level users the session may run
# as, to found a community.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
# a HYPOTHESIS given as a file name is the file beside this script
case "${HYPOTHESIS:-}" in ""|/*) ;; *) HYPOTHESIS="$here/$HYPOTHESIS" ;; esac
qa=${QA:-$HOME/dev/qa-evaluate-hypothesis}
skill_repo=${SKILL_REPO:-$(cd "$here/../.." && pwd)}
symposium=${SYMPOSIUM:-python3 $HOME/.claude/skills/symposium/scripts/main.py}
SYMPOSIUM=$symposium; export SYMPOSIUM
kind=${KIND:-eval}
case "$kind" in eval) runs_home=$HOME/.symposium-evaluate-hypothesis; member=${MEMBER:-lead} ;;
  corpus) runs_home=$HOME/.symposium-curate-data; member=${MEMBER:-qa_member} ;;
  *) echo "KIND is eval or corpus, not $kind" >&2; exit 2 ;;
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
cp "$prompt" "$dir/turn$n.prompt.md"
model=${MODEL:-claude-sonnet-5-5}
# the approval that allows publishing is a turn of its own: the roster for an evaluation, the review
# table for a corpus run; from it on, publishing is expected
if grep -qiE 'approve the roster|approve and publish' "$prompt"; then touch "$dir/approved"; echo "$turn" > "$dir/approved-turn"; fi
claude -p "$@" --model "$model" --allowedTools Bash Read Write Edit Glob Grep WebSearch WebFetch Skill ToolSearch Agent --permission-mode acceptEdits --output-format stream-json --verbose < "$prompt" > "$dir/turn$n.jsonl" 2> "$dir/turn$n.stderr" &
cpid=$!
python3 -I "$skill_repo/rehearsal/watch.py" \
  --events "$dir/turn$n.jsonl" --pid "$cpid" --model "$model" --community "${COMMUNITY:?set COMMUNITY}" \
  --read-only "${READ_ONLY:-}" --approved "$dir/approved" --abort-file "$dir/turn$n.abort" \
  --server-handles "${SERVER_HANDLES:-qametabroot}" \
  --forbid "$here,$skill_repo,$HOME/.claude/plans" \
  --max-usd "${MAX_USD:-15}" --max-minutes "${MAX_MINUTES:-240}" > "$dir/turn$n.watch" 2>&1 &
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
res=[]
for line in open(sys.argv[1],encoding='utf-8'):
    try: o=json.loads(line)
    except Exception: continue
    if o.get('type')=='result': res.append(o)
for r in res: print(r.get('result') or '', '\n\n[turns:', r.get('num_turns'), 'duration_s:', round((r.get('duration_ms') or 0)/1000), 'cost_usd:', r.get('total_cost_usd'), 'error:', r.get('is_error'), ']\n')
if not res: print('[no result event]')
PY
# the run's folder, copied for the checks: the one run of the skill on the machine
rm -rf "$dir/rundir"; mkdir -p "$dir/rundir"
src=$(ls -d "$runs_home/runs/"*/ 2>/dev/null | head -1 || true)
[ -n "$src" ] && cp "$src"run.json "$src"publishing.json "$src"goal_chooser.*.json "$dir/rundir/" 2>/dev/null || true
# every member's copy of each community's record, brought up to date before it is read; before a
# community exists there is nothing to sync, and the record rows are not reached
for community in $(printf '%s' "$COMMUNITY" | tr ',' ' '); do
  for m in "$HOME/.symposium/member/$community"/*/; do
    [ -d "$m" ] || continue
    handle=$(basename "$m")
    # shellcheck disable=SC2086
    if ! $symposium sync --user-context "$community/$handle" >> "$dir/turn$n.sync" 2>&1; then
      echo "turn $n: the record sync of $community/$handle failed — stop the run ($dir/turn$n.sync)"; exit 5
    fi
  done
done
community=${COMMUNITY%%,*}
record="$HOME/.symposium/member/$community/$member/record"
events=""; for f in "$dir"/turn*.jsonl; do events="$events --events $f"; done
# a session the watcher stopped has failed, whatever the rows reached say
if [ -f "$dir/turn$n.abort" ]; then
  echo "turn $n: the watcher stopped the session — stop the run ($dir/turn$n.abort)"; exit 4
fi
if [ "$kind" = corpus ]; then
  # shellcheck disable=SC2086
  set -- $events --corpus-run --record "$record" --partial
else
  approved=""; [ -f "$dir/approved-turn" ] && approved="--approved-turn $(cat "$dir/approved-turn")"
  known=""; [ -n "${KNOWN_ANSWER:-}" ] && known="--known-answer $KNOWN_ANSWER"
  stopped=""; [ -n "${STOPPED_AT_SIMILAR:-}" ] && stopped="--stopped-at-similar"
  # shellcheck disable=SC2086
  set -- $events --run-dir "$dir/rundir" --record "$record" --member-root "$HOME/.symposium/member" \
    --hypothesis "${HYPOTHESIS:-$here/hypothesis.txt}" $approved $known $stopped --partial
fi
if python3 -I "$skill_repo/rehearsal/check_run.py" "$@" > "$dir/turn$n.check" 2>&1; then
  echo "turn $n: rows reached so far pass ($dir/turn$n.check)"
else
  echo "turn $n: a row failed — stop the run ($dir/turn$n.check)"; exit 4
fi
