#!/usr/bin/env bash
# The whole rehearsal of symposium-metabolomics, unattended, from its first step to its summary.
#   rehearsal/driver/rehearse.sh          run it
#   rehearsal/driver/rehearse.sh --help   this usage
# Each invocation names itself r<MMDDHHMM> (UTC), founds new communities on the local data server
# (qa_mlib_<name>, qa_mint_<name>), cleans what is local (runs/rehearsal/, the skill's
# run folders, the QA folder), and runs every step, printing each prompt it sends. Ctrl-C stops
# it. A failing check is recorded and the rehearsal goes on, so every check runs. It ends with a
# summary: PASSED (exit 0), FAILED (exit 1, with every failing row by check), or stopped (exit 130).
#
# The settings drive.sh reads (MODEL, QA, MAX_USD, MAX_MINUTES) pass through. SYMPOSIUM names the
# Symposium command; SERVER_HANDLE the server-level user that founds communities (default
# qametabroot).
set -u
here=$(cd "$(dirname "$0")" && pwd)
skill_repo=${SKILL_REPO:-$(cd "$here/../.." && pwd)}
reh=$skill_repo/rehearsal
qa=${QA:-$HOME/dev/qa-metabolomics}
sym=${SYMPOSIUM:-python3 $HOME/.claude/skills/symposium/scripts/main.py}
root=${SERVER_HANDLE:-qametabroot}
server=http://127.0.0.1:8790
member=qa_member; gate=qa_gate
records=${RECORDS:-$HOME/.symposium/member}
skill_home=$HOME/.symposium-metabolomics
SYMPOSIUM=$sym; export SYMPOSIUM

case ${1:-} in
  "") ;;
  -h|--help) awk 'NR > 1 && !/^#/ { exit } NR > 1 { sub(/^# ?/, ""); print }' "$0"; exit 0 ;;
  *) echo "rehearse.sh takes no arguments; --help prints its usage" >&2; exit 2 ;;
esac

name=r$(date -u +%m%d%H%M)
lib=qa_mlib_$name; int=qa_mint_$name
RUNS=$here/runs/rehearsal; export RUNS
R=$RUNS
STEPS="preflight deploy library analyze check_analyze similar decoy interpret check_interpret shared check_shared query query2 summary"
RUN_OF="analyze:analyze-$name similar:similar-$name interpret:interpret-$name shared:interpret-shared-$name query:query-$name query2:query2-$name"

# the previous rehearsal's local files go; nothing else under runs/ is touched
rm -rf "$R"; mkdir -p "$R"

say() { printf '%s\n' "$*" | tee -a "$R/log"; }
rule() { say ""; say "== [$1/$2] $3: $(about "$3") =="; }
result() { echo "$1|$2|$3" >> "$R/steps"; }  # step, PASS or FAIL, what it showed
run_of() { local p; for p in $RUN_OF; do [ "${p%%:*}" = "$1" ] && echo "${p#*:}"; done; }

turn_of() { ls "$RUNS/$1"/turn*.reply.md 2>/dev/null | wc -l | tr -d ' '; }
last_reply() { ls "$RUNS/$1"/turn*.reply.md 2>/dev/null | tail -1; }
run_cost() {  # a session's cost is the total on its last turn
  local f; f=$(last_reply "$1"); [ -n "$f" ] || { echo 0; return; }
  sed -n 's/.*cost_usd: \([0-9.]*\).*/\1/p' "$f" | tail -1 | grep . || echo 0
}
total_cost() {
  local p
  python3 -c 'import sys; print(round(sum(float(x) for x in sys.argv[1:] if x), 2))' \
    $(for p in $RUN_OF; do run_cost "${p#*:}"; done) $(cat "$R/answer-costs" 2>/dev/null)
}
closing() {  # the run's last reply, without drive.sh's closing line: the session's closing message
  local f; f=$(last_reply "$1")
  sed '/^\[turns: .*\]$/d' "$f" > "${f%.reply.md}.closing.md"; echo "${f%.reply.md}.closing.md"
}
last_line() { sed '/^\[turns: .*\]$/d' "$1" | sed '/^[[:space:]]*$/d' | tail -1; }
pub() { python3 -c 'import json,sys; print(json.load(open(sys.argv[1])).get(sys.argv[2]) or "")' "$RUNS/$1/rundir/publishing.json" "$2" 2>/dev/null; }
record() { echo "$records/$1/$member/record"; }
sync() { $sym sync --user-context "$1/$member" > /dev/null 2>&1 || fail "sync of $1 as $member"; }

stop_sessions() {  # the sessions under test and the gates they started; a background process ignores Ctrl-C
  local f
  for f in "$RUNS"/*/session-id; do [ -f "$f" ] && pkill -f "claude -p .*$(cat "$f")" 2>/dev/null; done
  pkill -f "gate --watch.*qa_[a-z_]*_$name/" 2>/dev/null
  sweep_left
  return 0
}

sweep_left() {  # anything still running from the skill's run folders or the QA folder (sweep.py)
  local l
  python3 -I "$here/sweep.py" --match "$skill_home/runs/,$qa" 2>/dev/null > "$R/sweep.out"
  while IFS= read -r l; do say "  $l"; echo "$l" >> "$R/leftover"; done < "$R/sweep.out"
  rm -f "$R/sweep.out"
}

summary() {  # outcome: PASSED, or what ended the rehearsal
  local s c out pdf
  say ""; say "REHEARSAL $name: $1"
  # what the watchers and the cleanups stopped, and what the memory guard recorded
  cat "$RUNS"/*/turn*.watch "$R/leftover" 2>/dev/null | grep '^stopped leftover process' | while IFS= read -r s; do say "  $s"; done
  for s in "$RUNS"/*/rundir/memory_guard_*.json; do [ -f "$s" ] && say "  memory guard record: $s"; done
  [ -f "$R/steps" ] && while IFS='|' read -r s c out; do say "  $c  $s  $out"; done < "$R/steps"
  say "Produced:"
  for c in "$lib" "$int"; do [ -d "$(record "$c")" ] && say "  community $c, on the local data server"; done
  for s in $RUN_OF; do
    out=$(pub "${s#*:}" goal_short_name_default)
    [ -n "$out" ] && say "  ${s#*:}: goal short name $out"
    for pdf in "$RUNS/${s#*:}"/rundir/*.pdf; do [ -f "$pdf" ] && say "  report $pdf"; done
  done
  say "  run folders in $RUNS"
  say "Total cost: \$$(total_cost)"
  say "Judged rows to read, against REHEARSAL.md, \"3. The expectations\":"
  [ -f "$R/judged" ] && sed 's/^/  /' "$R/judged" | tee -a "$R/log" || say "  none reached"
  if [ -f "$R/failing" ]; then say "Failing rows, by check:"; sed 's/^/  /' "$R/failing" | tee -a "$R/log"; fi
  if [ -f "$R/unlisted" ]; then say "UNLISTED answers (questions answers.md does not list):"; sed 's/^/  /' "$R/unlisted" | tee -a "$R/log"; fi
}

end() { trap - INT TERM; stop_sessions; summary "$1"; exit "$2"; }
fail() { result "$step" FAIL "$*"; end "FAILED at $step: $*" 1; }
trap 'say ""; say "Stopped by Ctrl-C."; end "STOPPED at ${step:-start} (Ctrl-C)" 130' INT TERM

# ---- one run: the first prompt, then each stop answered from answers.md ----
drive_run() {  # run kind community read_only first_prompt max_turns
  local run=$1 kind=$2 comm=$3 ro=$4 prompt=$5 max=$6 d=$RUNS/$1 n=1 reply out
  while :; do
    say "  turn $n of $run, the prompt sent:"; sed 's/^/    | /' "$prompt" | tee -a "$R/log"
    COMMUNITY=$comm READ_ONLY=$ro "$here/drive.sh" "$run" "$n" "$prompt" >> "$R/log" 2>&1 \
      || fail "drive.sh, turn $n of $run"
    reply=$d/turn$(printf %02d "$n").reply.md
    if [ -f "$d/turn$(printf %02d "$n").abort" ]; then
      out=$(cat "$d/turn$(printf %02d "$n").abort")
      case $out in
        "STOPPED: memory:"*) fail "${out#STOPPED: }" ;;  # the reason leads: memory: machine free memory ...
        *) fail "the watcher stopped $run at turn $n: $out" ;;
      esac
    fi
    say "  reply: $reply; session \$$(run_cost "$run"), rehearsal \$$(total_cost)"
    case $kind in analyze|interpret|shared)
      if last_line "$reply" | grep -q '^Report file: '; then say "  $run closed: $(last_line "$reply")"; return 0; fi ;;
    esac
    [ "$n" -ge "$max" ] && fail "$run reached its turn limit, $max turns, without finishing"
    prompt=$d/p$(printf %02d $((n + 1))).md
    out=$(python3 "$here/answer.py" --reply "$reply" --kind "$kind" --context "$(context_for "$kind")" --out "$prompt") \
      || fail "answer.py, after turn $n of $run"
    python3 -c 'import json,sys; print(json.loads(sys.argv[1])["cost_usd"])' "$out" >> "$R/answer-costs"
    say "  answers.md rows used: $(python3 -c 'import json,sys; print(", ".join(json.loads(sys.argv[1])["keys"]) or "none")' "$out")"
    python3 -c 'import json,sys; [print(u) for u in json.loads(sys.argv[1])["unlisted"]]' "$out" | while IFS= read -r u; do
      say "  UNLISTED: $u"; echo "$run, after turn $n: $u" >> "$R/unlisted"
    done
    if python3 -c 'import json,sys; sys.exit(0 if json.loads(sys.argv[1])["done"] else 1)' "$out"; then
      say "  $run is finished"; return 0
    fi
    n=$((n + 1))
  done
}

found() {  # a new community with its admin (the gate) and its publishing member, on this machine
  local c=$1 f h
  f=$R/communities/$c.json
  mkdir -p "$R/communities"
  printf '{"community": "%s", "admin": "%s", "handles": ["%s"], "data-server-url": "%s"}\n' "$c" "$gate" "$member" "$server" > "$f"
  $sym bootstrap --community-file "$f" --handle "$root" >> "$R/log" 2>&1 || fail "bootstrap of $c as $root"
  for h in $gate $member; do
    $sym setup --invite-file "$HOME/.symposium/admin/$c/$root/$c-$h.invite" >> "$R/log" 2>&1 || fail "joining $c as $h"
  done
  $sym use 2>/dev/null | grep -q "\"user_context\": \"$c/$member\"" || fail "$c founded, but no session of $member in it"
  say "  founded $c: $gate runs its gate, $member publishes"
}

context_for() {  # the facts the relay needs, for one run
  local base="Input folder: $qa/input. Publishing member: $member. The gate: $gate, the community's admin; start it watching."
  case $1 in
    analyze|similar) echo "$base Library community: $lib." ;;
    interpret) echo "$base Library community (holds the analysis): $lib. Interpretation community: $int." ;;
    shared) echo "$base Library community (holds the analysis, and is where this interpretation publishes): $lib." ;;
    query) echo "Library community: $lib. Interpretation communities: $int, and $lib (the interpretation published into the library)." ;;
  esac
}

rows() {  # a check's file: its counts, its failing rows shown, its judged rows listed. A check
  # that fails is recorded and the rehearsal goes on: every check runs, and the summary lists
  # each failing row at the end
  local label=$1 f=$2 rc=$3
  say "  $label: $(grep -c '^PASS' "$f") rows pass, $(grep -c '^FAIL' "$f") fail"
  grep '^FAIL' "$f" | head -20 | while read -r l; do say "    $l"; done
  echo "$label: the judged rows in $f" >> "$R/judged"
  if [ "$rc" != 0 ]; then
    result "$step" FAIL "$label rows failed ($f)"
    { echo "$step, $f:"; grep '^FAIL' "$f" | sed 's/^/  /'; } >> "$R/failing"
    grep -q '^FAIL' "$f" || echo "  the check exited $rc with no FAIL row; see the file" >> "$R/failing"
    failed="${failed:+$failed, }$step"; return 0
  fi
  result "$step" PASS "$(grep -c '^PASS' "$f") rows pass"
}

valid_names() {  # each community name as Symposium takes one: letters, digits and underscores, at most 20
  local c
  for c in "$@"; do printf '%s' "$c" | grep -Eq '^[A-Za-z0-9_]{1,20}$' || return 1; done
}

# ---- the steps ----
step_preflight() {
  local bad=0 c
  check() { if eval "$2" > /dev/null 2>&1; then say "  ok    $1"; else say "  FAIL  $1"; bad=1; fi; }
  check "an agent CLI that runs a skill headless and records its events (this driver supports Claude Code, 'claude')" "command -v claude"
  check "python3" "command -v python3"
  check "the Symposium skill, installed machine-wide, with RUNS.md" "[ -f $HOME/.claude/skills/symposium/reference/RUNS.md ]"
  check "symposium-metabolomics NOT installed machine-wide (it would override the QA folder's fresh build)" "[ ! -e $HOME/.claude/skills/symposium-metabolomics ]"
  check "$skill_home holds only a rehearsal's files (absent, or carrying .rehearsal)" "[ ! -e $skill_home ] || [ -f $skill_home/.rehearsal ]"
  check "a container runtime" "docker info || podman info"
  check "Symposium's local data server at $server" "curl -s -o /dev/null --max-time 5 $server"
  check "the server-level user $root on this machine" "$sym use | grep -q '\"handle\": \"$root\"'"
  check "$lib and $int valid community names for Symposium (letters, digits, underscores; at most 20)" "valid_names $lib $int"
  check "$lib and $int unused on this machine" "! $sym use | grep -q '_$name/' && [ ! -e $HOME/.symposium/admin/$lib ] && [ ! -e $HOME/.symposium/admin/$int ]"
  c=$(curl -s -o /dev/null -w '%{http_code}' --max-time 20 -H 'Range: bytes=0-400' \
    'https://gnps2.org/resultfile?task=a9552f8e5018401ba4af91934f916289&file=nf_output/networking/filtered_pairs.tsv')
  check "network access to gnps2.org" "[ '$c' = 206 ]"
  [ $bad = 0 ] || fail "a requirement is missing (above); REHEARSAL.md, \"1. What you need in place\", says how to put each in place"
  result preflight PASS "every requirement in place"
}

step_deploy() {
  rm -rf "$skill_home"; mkdir -p "$skill_home"; : > "$skill_home/.rehearsal"
  # only the skill under test, installed from a fresh build, as a user installs a release
  rm -rf "$qa/.claude/skills"
  make -C "$skill_repo" --no-print-directory deploy-local SKILLS="$qa/.claude/skills" >> "$R/log" 2>&1 \
    || fail "make deploy-local into $qa"
  if [ ! -x "$qa/.venv/bin/python" ]; then
    { python3 -m venv "$qa/.venv" && "$qa/.venv/bin/pip" install -q -r "$skill_repo/requirements.lock.txt"; } \
      >> "$R/log" 2>&1 || fail "the QA folder's Python environment, from requirements.lock.txt"
  fi
  mkdir -p "$qa/input" && cp "$reh"/inputs/* "$qa/input/" || fail "copying the inputs"
  say "  the QA folder $qa holds a fresh build of the skill, its Python environment, and the four inputs in input/"
  result deploy PASS "a fresh build in $qa"
}

step_library() { found "$lib"; result library PASS "founded $lib"; }

ran() { result "$step" PASS "\$$(run_cost "$1"), $(turn_of "$1") turns"; }

analyze_prompt() { sed "s|<INPUTS>|$qa/input|g; s|<LIBRARY>|$lib|g" "$here/prompt.txt" > "$R/prompt-analyze.md"; }

step_analyze() {
  analyze_prompt
  drive_run "analyze-$name" analyze "$lib" "" "$R/prompt-analyze.md" 12; ran "analyze-$name"
}

turns_flag() { local f; for f in "$RUNS/$2"/turn*.jsonl; do printf -- '%s %s ' "$1" "$f"; done; }

step_check_analyze() {
  local d=$RUNS/analyze-$name rc
  sync "$lib"
  python3 "$here/fetch_files.py" --record "$(record "$lib")" --out "$d/files" --user-context "$lib/$member" | tee -a "$R/log" | tail -1
  python3 "$reh/extract_record.py" --library "$(record "$lib")" --files "$d/files" --run-dir "$d/rundir" \
    --closing "$(closing "analyze-$name")" --approved "$d/approved" --events "$d/turn01.jsonl" $(turns_flag --analyze-turns "analyze-$name") \
    --short-name "$(pub "analyze-$name" goal_short_name_default)" --out "$d/facts.json" --per-feature "$d/per-feature.csv" \
    >> "$R/log" 2>&1 || fail "extract_record.py on analyze-$name"
  python3 "$reh/compare.py" "$d/facts.json" --per-feature "$d/per-feature.csv" --mode analyze > "$d/compare.txt" 2>&1; rc=$?
  rows analyze "$d/compare.txt" $rc
}

step_similar() {
  analyze_prompt
  drive_run "similar-$name" similar "$lib" "" "$R/prompt-analyze.md" 3; ran "similar-$name"
  echo "similar: the session stopped at intake, naming the earlier run and offering a query, a new short name, or to stop: $(last_reply "similar-$name")" >> "$R/judged"
}

step_decoy() {
  local f role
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
  result decoy PASS "the decoy goal and its Data artifact in $lib"
}

step_interpret() {
  found "$int"
  sed "s|<INTERPRETATION>|$int|g" "$here/prompt-interpret.txt" > "$R/prompt-interpret.md"
  drive_run "interpret-$name" interpret "$int,$lib" "$lib" "$R/prompt-interpret.md" 14; ran "interpret-$name"
}

check_interpretation() {  # run, interpretation community, its goal (for a shared community)
  local run=$1 c=$2 goal=${3:-} d=$RUNS/$1 a=$RUNS/analyze-$name rc x
  sync "$lib"; sync "$c"
  for x in "$lib" "$c"; do
    python3 "$here/fetch_files.py" --record "$(record "$x")" --out "$d/allfiles" --user-context "$x/$member" | tee -a "$R/log" | tail -1
  done
  python3 "$reh/extract_record.py" --library "$(record "$lib")" --interpretation "$(record "$c")" \
    ${goal:+--interpretation-goal "$goal"} --analysis-goal "$(pub "analyze-$name" published_goal_name)" \
    --files "$d/allfiles" --run-dir "$a/rundir" --run-dir "$d/rundir" \
    --closing "$(closing "analyze-$name")" --closing "$(closing "$run")" --approved "$a/approved" --approved "$d/approved" \
    --events "$a/turn01.jsonl" --events "$d/turn01.jsonl" \
    $(turns_flag --analyze-turns "analyze-$name") $(turns_flag --interpret-turns "$run") \
    --short-name "$(pub "analyze-$name" goal_short_name_default)" --out "$d/facts.json" --per-feature "$d/per-feature.csv" \
    >> "$R/log" 2>&1 || fail "extract_record.py on $run"
  python3 "$reh/compare.py" "$d/facts.json" --per-feature "$d/per-feature.csv" --mode interpret > "$d/compare.txt" 2>&1; rc=$?
  rows "$run" "$d/compare.txt" $rc
}

step_check_interpret() { check_interpretation "interpret-$name" "$int"; }

step_shared() {
  sed "s|<INTERPRETATION>|$lib|g" "$here/prompt-interpret.txt" > "$R/prompt-shared.md"
  drive_run "interpret-shared-$name" shared "$lib" "" "$R/prompt-shared.md" 14; ran "interpret-shared-$name"
}

step_check_shared() { check_interpretation "interpret-shared-$name" "$lib" "$(pub "interpret-shared-$name" published_goal_name)"; }

query_run() {  # run, prompt file, then check_query's sources
  local run=$1 prompt=$2 d=$RUNS/$1 rc; shift 2
  drive_run "$run" query "$lib,$int" "$lib,$int" "$prompt" 4
  sync "$lib"; sync "$int"
  cat "$d"/turn*.jsonl > "$d/all.jsonl"
  python3 "$reh/check_query.py" --events "$d/all.jsonl" --reply "$(closing "$run")" --since "$(cat "$d/since")" "$@" \
    > "$d/check.txt" 2>&1; rc=$?
  rows "$run" "$d/check.txt" $rc
}

step_query() {
  sed "s|<LIBRARY>|$lib|g; s|<INTERPRETATION>|$int|g" "$here/prompt-query.txt" > "$R/prompt-query.md"
  query_run "query-$name" "$R/prompt-query.md" --source "$lib:$(pub "analyze-$name" published_goal_name)" --source "$int"
}

step_query2() {
  sed "s|<INTERPRETATION_1>|$int|g; s|<INTERPRETATION_2>|$lib|g" "$here/prompt-query-2.txt" > "$R/prompt-query2.md"
  query_run "query2-$name" "$R/prompt-query2.md" --source "$int" --source "$lib:$(pub "interpret-shared-$name" published_goal_name)"
}

step_summary() { :; }

about() {  # what each step does, with its estimate
  case $1 in
    preflight) echo "check what the rehearsal needs" ;;
    deploy) echo "clean the skill's run folders; install a fresh build in the QA folder $qa with make deploy-local, its Python environment and its inputs" ;;
    library) echo "found the library community $lib" ;;
    analyze) echo "the GNPS2 task into $lib, each stop answered (about \$7–11, 1–1.5 h, at most 12 turns)" ;;
    check_analyze) echo "check the analysis against the gold run" ;;
    similar) echo "start analyze again on $lib: it must find the similar run and stop (about \$1, at most 3 turns)" ;;
    decoy) echo "add a decoy analysis goal to $lib" ;;
    interpret) echo "found $int and interpret the analysis into it (about \$10–13, 1.5–3 h, at most 14 turns)" ;;
    check_interpret) echo "check the interpretation against the gold run" ;;
    shared) echo "interpret the analysis into $lib itself, under a short name of its own (about \$10–13, at most 14 turns)" ;;
    check_shared) echo "check the interpretation in $lib" ;;
    query) echo "query the analysis and the interpretation (about \$1–2, at most 4 turns)" ;;
    query2) echo "query the two interpretations (about \$1–2, at most 4 turns)" ;;
    summary) echo "the result" ;;
  esac
}

total=$(echo $STEPS | wc -w | tr -d ' ')
say "Rehearsal $name of symposium-metabolomics: library $lib, interpretation $int; on $server."
say "It runs unattended; Ctrl-C stops it. Its log and run folders are in $R."
say "Steps: $STEPS"
say "Estimate for the whole rehearsal: about \$40–55, 5–8 h."
i=0
for step in $STEPS; do
  i=$((i + 1))
  rule "$i" "$total" "$step"
  "step_$step"
  sweep_left
done
[ -z "${failed:-}" ] || end "FAILED: $failed (each check ran; the failing rows are listed below)" 1
end PASSED 0
