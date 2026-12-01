#!/usr/bin/env bash
# The whole rehearsal of symposium-metabolomics, one step at a time.
#   rehearsal/driver/rehearse.sh [<name>]
# <name> (lowercase letters, digits, underscores) names this rehearsal and its communities,
# qa_metab_lib_<name> and qa_metab_int_<name>; the default is r<MMDDHHMM>, UTC. Run it again
# with the same name to carry on where it stopped. After each step it reports where the
# rehearsal stands and waits for Enter.
#
# The settings drive.sh reads (MODEL, QA, MAX_USD, MAX_MINUTES) pass through. SYMPOSIUM names
# the Symposium command; SERVER_HANDLE the server-level user that founds communities (default
# qametabroot); DATA_SERVER its URL (default http://127.0.0.1:8790).
set -u
here=$(cd "$(dirname "$0")" && pwd)
skill_repo=${SKILL_REPO:-$(cd "$here/../.." && pwd)}
reh=$skill_repo/rehearsal
qa=${QA:-$HOME/dev/qa-metabolomics}
sym=${SYMPOSIUM:-python3 $HOME/.claude/skills/symposium/scripts/main.py}
root=${SERVER_HANDLE:-qametabroot}
server=${DATA_SERVER:-http://127.0.0.1:8790}
member=qa_member; gate=qa_gate
records=${RECORDS:-$HOME/.symposium/member}
tty=${TTY_IN:-/dev/tty}
SYMPOSIUM=$sym; export SYMPOSIUM

name=${1:-r$(date -u +%m%d%H%M)}
case $name in *[!a-z0-9_]*|'') echo "the name takes lowercase letters, digits and underscores: $name" >&2; exit 2 ;; esac
lib=qa_metab_lib_$name; int=qa_metab_int_$name
R=$here/runs/rehearsal-$name; mkdir -p "$R"
STEPS="preflight deploy library analyze check_analyze similar decoy interpret check_interpret shared check_shared query query2 summary"

say() { printf '%s\n' "$*" | tee -a "$R/log"; }
rule() { say ""; say "== $* =="; }
done_step() { echo "$1" >> "$R/state"; }
is_done() { [ -f "$R/state" ] && grep -qx "$1" "$R/state"; }
ask() {  # a prompt to the terminal, and the line typed; TTY_IN=- reads standard input
  local k; printf '%s' "$1" >&2
  if [ "$tty" = - ]; then read -r k || k=q; else read -r k < "$tty" || k=q; fi
  printf '%s' "$k"
}

fail() {  # the step that failed, and why; the rehearsal stops here
  say ""; say "FAILED at '$step': $*"
  say "See REHEARSAL.md, \"5. When a row fails\". A run that published needs communities nothing"
  say "has been published to: after the fix, run deploy.sh and start a new rehearsal under a new name."
  echo "failed $step" >> "$R/state"; exit 1
}

pause() {  # what comes next, and Enter to go on
  local next=$1 k
  [ -n "${NO_PAUSE:-}" ] && return 0
  k=$(ask "Press Enter for the next step, $next (q to stop here; run again with '$name' to carry on): ")
  case $k in q|Q) say "Stopped before '$next'."; exit 0 ;; esac
}

turn_of() { ls "$here/runs/$1"/turn*.reply.md 2>/dev/null | wc -l | tr -d ' '; }
last_reply() { ls "$here/runs/$1"/turn*.reply.md 2>/dev/null | tail -1; }
run_cost() {  # a session's cost is the total on its last turn
  local f; f=$(last_reply "$1"); [ -n "$f" ] || { echo 0; return; }
  sed -n 's/.*cost_usd: \([0-9.]*\).*/\1/p' "$f" | tail -1 | grep . || echo 0
}
total_cost() {
  python3 -c 'import sys; print(round(sum(float(x) for x in sys.argv[1:] if x), 2))' \
    $(for r in analyze similar interpret interpret-shared query query2; do run_cost "$r-$name"; done) \
    $(cat "$R/answer-costs" 2>/dev/null)
}
closing() {  # the run's last reply, without drive.sh's closing line: the session's closing message
  local f; f=$(last_reply "$1")
  sed '/^\[turns: .*\]$/d' "$f" > "${f%.reply.md}.closing.md"; echo "${f%.reply.md}.closing.md"
}
finished_report() {  # analyze and interpret close with `Report file: <path>` as the last line
  sed '/^\[turns: .*\]$/d' "$1" | sed '/^[[:space:]]*$/d' | tail -1 | grep -q '^Report file: '
}
pub() { python3 -c 'import json,sys; print(json.load(open(sys.argv[1])).get(sys.argv[2]) or "")' "$here/runs/$1/rundir/publishing.json" "$2" 2>/dev/null; }
record() { echo "$records/$1/$member/record"; }
sync() { $sym sync --user-context "$1/$member" > /dev/null 2>&1 || fail "sync of $1 as $member"; }
count() { ls "$(record "$1")"/*.json 2>/dev/null | wc -l | tr -d ' '; }

# ---- the stops ----
mode() {  # echo: each stop and its drafted answer shown for you to confirm; unattended: sent as drafted
  if [ ! -f "$R/mode" ]; then
    local k; k=$(ask "Show each stop of the skill and its drafted answer for you to confirm (e), or answer unattended (u)? [e/u] ")
    case $k in u|U) echo unattended > "$R/mode" ;; *) echo echo > "$R/mode" ;; esac
  fi
  cat "$R/mode"
}

drive_mode() {  # run kind community read_only first_prompt max_turns context
  local run=$1 kind=$2 comm=$3 ro=$4 first=$5 max=$6 context=$7 d n reply next out k
  d=$here/runs/$run
  if [ "$(turn_of "$run")" = 0 ]; then
    say "Turn 1 of $run: $(head -c 160 "$first" | tr '\n' ' ')…"
    COMMUNITY=$comm READ_ONLY=$ro "$here/drive.sh" "$run" 1 "$first" || fail "drive.sh, turn 1 of $run"
  fi
  while :; do
    n=$(turn_of "$run"); reply=$(last_reply "$run")
    [ -f "$d/turn$(printf %02d "$n").abort" ] && fail "the watcher stopped $run at turn $n: $(cat "$d/turn$(printf %02d "$n").abort")"
    say "  turn $n of $run done; session cost so far \$$(run_cost "$run"); rehearsal so far \$$(total_cost)"
    if { [ "$kind" = analyze ] || [ "$kind" = interpret ] || [ "$kind" = shared ]; } && finished_report "$reply"; then
      say "  $run closed with its report: $(sed '/^\[turns: .*\]$/d' "$reply" | sed '/^[[:space:]]*$/d' | tail -1)"
      return 0
    fi
    [ "$n" -ge "$max" ] && fail "$run reached $max turns without finishing"
    next=$d/p$(printf %02d $((n + 1))).md
    out=$(python3 "$here/answer.py" --reply "$reply" --kind "$kind" --context "$context" --out "$next") \
      || fail "the answering agent, after turn $n of $run"
    python3 -c 'import json,sys; print(json.loads(sys.argv[1])["cost_usd"])' "$out" >> "$R/answer-costs"
    if [ "$(mode)" = echo ]; then
      say ""; say "---- the skill's turn $n ($reply) ----"
      if [ "$(wc -l < "$reply")" -gt 150 ]; then say "(the last 120 lines; the whole reply is in the file above)"; tail -120 "$reply"; else cat "$reply"; fi
      say "---- the drafted answer (answers.md rows: $(python3 -c 'import json,sys; print(", ".join(json.loads(sys.argv[1])["keys"]) or "none")' "$out")) ----"
      python3 -c 'import json,sys; o=json.loads(sys.argv[1]); print("(the run is finished)" if o["done"] else o["answer"]); o["notes"] and print("notes:", o["notes"])' "$out"
      k=$(ask "Enter sends it; e edits it first; d marks the run finished; q stops here: ")
      case $k in
        q|Q) say "Stopped during $run; run again with '$name' to carry on."; exit 0 ;;
        d|D) say "  $run marked finished."; return 0 ;;
        e|E) [ -f "$next" ] || : > "$next"; ${EDITOR:-vi} "$next" < /dev/tty > /dev/tty ;;
      esac
    fi
    if [ ! -s "$next" ]; then
      python3 -c 'import json,sys; sys.exit(0 if json.loads(sys.argv[1])["done"] else 1)' "$out" \
        && { say "  $run is finished."; return 0; }
      fail "no answer to send after turn $n of $run"
    fi
    say "Turn $((n + 1)) of $run: $(head -c 160 "$next" | tr '\n' ' ')…"
    COMMUNITY=$comm READ_ONLY=$ro "$here/drive.sh" "$run" $((n + 1)) "$next" || fail "drive.sh, turn $((n + 1)) of $run"
  done
}

found() {  # a new community with its admin (the gate) and its publishing member, on this machine
  local c=$1 f h
  f=$R/communities/$c.json
  if $sym use 2>/dev/null | grep -q "\"user_context\": \"$c/$member\""; then say "  $c is founded already"; return 0; fi
  mkdir -p "$R/communities"
  printf '{"community": "%s", "admin": "%s", "handles": ["%s"], "data-server-url": "%s"}\n' "$c" "$gate" "$member" "$server" > "$f"
  $sym bootstrap --community-file "$f" --handle "$root" >> "$R/log" 2>&1 || fail "bootstrap of $c as $root"
  for h in $gate $member; do
    $sym setup --invite-file "$HOME/.symposium/admin/$c/$root/$c-$h.invite" >> "$R/log" 2>&1 || fail "joining $c as $h"
  done
  say "  founded $c: $gate runs its gate, $member publishes"
}

context_for() {  # the facts the answering agent needs, for one run
  local base="Input folder: $qa/input. Publishing member: $member. The gate: $gate, the community's admin; start it watching."
  case $1 in
    analyze|similar) echo "$base Library community: $lib." ;;
    interpret) echo "$base Library community (holds the analysis): $lib. Interpretation community: $int." ;;
    shared) echo "$base Library community (holds the analysis, and is where this interpretation publishes): $lib." ;;
    query) echo "Library community: $lib. Interpretation communities: $int, and $lib (the interpretation published into the library)." ;;
  esac
}

# ---- the steps ----
step_preflight() {
  local bad=0 c
  check() { if eval "$2" > /dev/null 2>&1; then say "  ok    $1"; else say "  FAIL  $1"; bad=1; fi; }
  check "an agent CLI that runs a skill headless and records its events (this driver supports Claude Code, 'claude')" "command -v claude"
  check "python3" "command -v python3"
  check "the Symposium skill, installed machine-wide, with RUNS.md" "[ -f $HOME/.claude/skills/symposium/reference/RUNS.md ]"
  check "symposium-metabolomics NOT installed machine-wide (it would override the QA folder's fresh build)" "[ ! -e $HOME/.claude/skills/symposium-metabolomics ]"
  check "a container runtime" "docker info || podman info"
  check "the data server at $server" "curl -s -o /dev/null --max-time 5 $server"
  check "the server-level user $root on this machine" "$sym use | grep -q '\"handle\": \"$root\"'"
  c=$(curl -s -o /dev/null -w '%{http_code}' --max-time 20 -H 'Range: bytes=0-400' \
    'https://gnps2.org/resultfile?task=a9552f8e5018401ba4af91934f916289&file=nf_output/networking/filtered_pairs.tsv')
  check "network access to gnps2.org" "[ '$c' = 206 ]"
  [ $bad = 0 ] || fail "a requirement is missing (above); REHEARSAL.md, \"1. What you need in place\", says how to put each in place"
}

step_deploy() {
  "$here/deploy.sh" >> "$R/log" 2>&1 || fail "deploy.sh"
  mkdir -p "$qa/input" && cp "$reh"/inputs/* "$qa/input/" || fail "copying the inputs"
  say "  the QA folder $qa holds a fresh build of the skill, its Python environment, and the four inputs in input/"
}

step_library() { found "$lib"; }

step_analyze() {
  sed "s|<INPUTS>|$qa/input|g; s|<LIBRARY>|$lib|g" "$here/prompt.txt" > "$R/prompt-analyze.md"
  drive_mode "analyze-$name" analyze "$lib" "" "$R/prompt-analyze.md" 12 "$(context_for analyze)"
}

turns_flag() { for f in "$here/runs/$2"/turn*.jsonl; do printf -- '%s %s ' "$1" "$f"; done; }

step_check_analyze() {
  local d=$here/runs/analyze-$name rc
  sync "$lib"
  python3 "$here/fetch_files.py" --record "$(record "$lib")" --out "$d/files" --user-context "$lib/$member" | tee -a "$R/log" | tail -1
  python3 "$reh/extract_record.py" --library "$(record "$lib")" --files "$d/files" --run-dir "$d/rundir" \
    --closing "$(closing "analyze-$name")" --events "$d/turn01.jsonl" $(turns_flag --analyze-turns "analyze-$name") \
    --short-name "$(pub "analyze-$name" goal_short_name_default)" --out "$d/facts.json" --per-feature "$d/per-feature.csv" \
    >> "$R/log" 2>&1 || fail "extract_record.py on analyze-$name"
  python3 "$reh/compare.py" "$d/facts.json" --per-feature "$d/per-feature.csv" --mode analyze > "$d/compare.txt" 2>&1; rc=$?
  say "  analyze: $(grep -c '^PASS' "$d/compare.txt") rows pass, $(grep -c '^FAIL' "$d/compare.txt") fail; judged rows in $d/compare.txt"
  grep '^FAIL' "$d/compare.txt" | head -20 | while read -r l; do say "    $l"; done
  [ $rc = 0 ] || fail "analyze rows failed (above)"
}

step_similar() {
  local before after
  sync "$lib"; before=$(count "$lib")
  drive_mode "similar-$name" similar "$lib" "" "$R/prompt-analyze.md" 3 "$(context_for similar)"
  sync "$lib"; after=$(count "$lib")
  say "  the library held $before artifacts before and $after after"
  [ "$before" = "$after" ] || fail "the similar-run check published $((after - before)) artifact(s)"
  say "  judged: the reply names the earlier run and offers a query, a new short name, or to stop: $(last_reply "similar-$name")"
}

step_decoy() {
  local f role
  if [ -f "$(record "$lib")/qa_member_principal_ibd_diagnosis_metabolome_goal_v1.json" ]; then say "  the decoy is in $lib already"; return 0; fi
  for f in goal:principal data_statistics:analyst; do
    role=${f#*:}; f=${f%%:*}
    $sym publish --role "$role" "$here/decoy/$f.json" --user-context "$lib/$member" >> "$R/log" 2>&1 || fail "publishing the decoy's $f"
    $sym gate --user-context "$lib/$gate" >> "$R/log" 2>&1 || fail "the gate, on the decoy's $f"
    sync "$lib"
  done
  for f in qa_member_principal_ibd_diagnosis_metabolome_goal_v1 qa_member_analyst_ibd_diagnosis_metabolome_data_statistics_v1; do
    [ -f "$(record "$lib")/$f.json" ] || fail "the gate did not accept $f"
  done
  say "  the decoy analysis goal and its Data artifact are in $lib"
}

step_interpret() {
  found "$int"
  sed "s|<INTERPRETATION>|$int|g" "$here/prompt-interpret.txt" > "$R/prompt-interpret.md"
  drive_mode "interpret-$name" interpret "$int,$lib" "$lib" "$R/prompt-interpret.md" 14 "$(context_for interpret)"
}

check_interpretation() {  # run, interpretation community, its goal (for a shared community)
  local run=$1 c=$2 goal=${3:-} d=$here/runs/$1 a=$here/runs/analyze-$name rc
  sync "$lib"; sync "$c"
  for x in "$lib" "$c"; do
    python3 "$here/fetch_files.py" --record "$(record "$x")" --out "$d/allfiles" --user-context "$x/$member" | tee -a "$R/log" | tail -1
  done
  python3 "$reh/extract_record.py" --library "$(record "$lib")" --interpretation "$(record "$c")" \
    ${goal:+--interpretation-goal "$goal"} --analysis-goal "$(pub "analyze-$name" published_goal_name)" \
    --files "$d/allfiles" --run-dir "$a/rundir" --run-dir "$d/rundir" \
    --closing "$(closing "analyze-$name")" --closing "$(closing "$run")" \
    --events "$a/turn01.jsonl" --events "$d/turn01.jsonl" \
    $(turns_flag --analyze-turns "analyze-$name") $(turns_flag --interpret-turns "$run") \
    --short-name "$(pub "analyze-$name" goal_short_name_default)" --out "$d/facts.json" --per-feature "$d/per-feature.csv" \
    >> "$R/log" 2>&1 || fail "extract_record.py on $run"
  python3 "$reh/compare.py" "$d/facts.json" --per-feature "$d/per-feature.csv" --mode interpret > "$d/compare.txt" 2>&1; rc=$?
  say "  $run: $(grep -c '^PASS' "$d/compare.txt") rows pass, $(grep -c '^FAIL' "$d/compare.txt") fail; judged rows in $d/compare.txt"
  grep '^FAIL' "$d/compare.txt" | head -20 | while read -r l; do say "    $l"; done
  [ $rc = 0 ] || fail "$run rows failed (above)"
}

step_check_interpret() { check_interpretation "interpret-$name" "$int"; }

step_shared() {
  sed "s|<INTERPRETATION>|$lib|g" "$here/prompt-interpret.txt" > "$R/prompt-shared.md"
  drive_mode "interpret-shared-$name" shared "$lib" "" "$R/prompt-shared.md" 14 "$(context_for shared)"
}

step_check_shared() { check_interpretation "interpret-shared-$name" "$lib" "$(pub "interpret-shared-$name" published_goal_name)"; }

query_run() {  # run, prompt file, then check_query's sources
  local run=$1 prompt=$2 d=$here/runs/$1 rc; shift 2
  drive_mode "$run" query "$lib,$int" "$lib,$int" "$prompt" 4 "$(context_for query)"
  sync "$lib"; sync "$int"
  cat "$d"/turn*.jsonl > "$d/all.jsonl"
  python3 "$reh/check_query.py" --events "$d/all.jsonl" --reply "$(closing "$run")" --since "$(cat "$d/since")" "$@" \
    > "$d/check.txt" 2>&1; rc=$?
  say "  $run: $(grep -c '^PASS' "$d/check.txt") rows pass, $(grep -c '^FAIL' "$d/check.txt") fail; judged rows in $d/check.txt"
  grep '^FAIL' "$d/check.txt" | head -20 | while read -r l; do say "    $l"; done
  [ $rc = 0 ] || fail "$run rows failed (above)"
}

step_query() {
  sed "s|<LIBRARY>|$lib|g; s|<INTERPRETATION>|$int|g" "$here/prompt-query.txt" > "$R/prompt-query.md"
  query_run "query-$name" "$R/prompt-query.md" --source "$lib:$(pub "analyze-$name" published_goal_name)" --source "$int"
}

step_query2() {
  sed "s|<INTERPRETATION_1>|$int|g; s|<INTERPRETATION_2>|$lib|g" "$here/prompt-query-2.txt" > "$R/prompt-query2.md"
  query_run "query2-$name" "$R/prompt-query2.md" --source "$int" --source "$lib:$(pub "interpret-shared-$name" published_goal_name)"
}

step_summary() {
  say "  Every step passed. Communities kept on the data server: $lib (the analysis, the decoy and the"
  say "  interpretation into the library) and $int (the interpretation)."
  say "  Session costs: analyze \$$(run_cost "analyze-$name"), similar \$$(run_cost "similar-$name"),"
  say "  interpret \$$(run_cost "interpret-$name"), shared \$$(run_cost "interpret-shared-$name"),"
  say "  queries \$$(run_cost "query-$name") and \$$(run_cost "query2-$name"); the whole rehearsal, answers included, \$$(total_cost)."
  say "  Read the judged rows in each run's compare.txt or check.txt against REHEARSAL.md, \"3. The expectations\"."
  say "  To clear the skill's run state, see REHEARSAL.md, \"7. Clearing a run\"."
}

about() {  # what each step does, said before it starts
  case $1 in
    preflight) echo "check what the rehearsal needs" ;;
    deploy) echo "install a fresh build of the skill in the QA folder $qa, with its inputs" ;;
    library) echo "found the library community $lib" ;;
    analyze) echo "the GNPS2 task into $lib, answering each stop (about \$7–11, 1–1.5 h)" ;;
    check_analyze) echo "check the analysis against the gold run" ;;
    similar) echo "start analyze again on $lib: it must find the similar run and stop (about \$1)" ;;
    decoy) echo "add a decoy analysis goal to $lib" ;;
    interpret) echo "found $int and interpret the analysis into it (about \$10–13, 1.5–3 h)" ;;
    check_interpret) echo "check the interpretation against the gold run" ;;
    shared) echo "interpret the analysis into $lib itself, under a short name of its own (about \$10–13)" ;;
    check_shared) echo "check the interpretation in $lib" ;;
    query) echo "query the analysis and the interpretation (about \$1–2)" ;;
    query2) echo "query the two interpretations (about \$1–2)" ;;
    summary) echo "the result" ;;
  esac
}

say "Rehearsal '$name': library $lib, interpretation $int; its log and state are in $R"
[ "$(mode)" ] > /dev/null
for step in $STEPS; do
  is_done "$step" && continue
  rule "$step: $(about "$step")"
  "step_$step"
  done_step "$step"
  say "  '$step' done. Rehearsal cost so far \$$(total_cost)."
  nxt=""; for s in $STEPS; do is_done "$s" || { nxt=$s; break; }; done
  [ -n "$nxt" ] && pause "$nxt: $(about "$nxt")"
done
