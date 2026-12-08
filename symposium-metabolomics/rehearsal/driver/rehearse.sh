#!/usr/bin/env bash
# The whole rehearsal of symposium-metabolomics, unattended, from its first step to its summary.
#   rehearsal/driver/rehearse.sh                      run it
#   rehearsal/driver/rehearse.sh --library <community> run it from interpret, on that library
#   rehearsal/driver/rehearse.sh --help               this usage
# Each invocation names itself r<MMDDHHMM> (UTC), founds new communities on the local data server
# (qa_mlib_<name>, qa_mint_<name>), cleans what is local (runs/rehearsal/, the skill's
# run folders, the QA folder), and runs every step, printing each prompt it sends. Ctrl-C stops
# it. Only a hard stop ends it early (rehearsal/watch.py: memory, a run's spend budget,
# publishing into a community it did not create); a session's other faults are for the checks.
# A step whose prerequisite was not produced is NOT REACHED, and every step that can run, runs.
# It ends with a summary: each milestone check, PASS, FAIL or NOT FOUND, then one verdict line
# (rehearsal/verdict.py): "Rehearsal passed." (exit 0), or FAILED with the root cause to fix first
# (exit 1); exit 130 on Ctrl-C.
#
# --library names an existing library community whose one analysis (besides the decoy) interpret
# reads: the library, analyze and decoy steps are then skipped and the rehearsal starts at
# interpret, into a new interpretation community.
#
# The settings drive.sh reads (MODEL, QA) pass through. SYMPOSIUM names the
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

library=
usage_error() { echo "rehearse.sh: $1; --help prints its usage" >&2; exit 2; }
case ${1:-} in
  "") ;;
  -h|--help) awk 'NR > 1 && !/^#/ { exit } NR > 1 { sub(/^# ?/, ""); print }' "$0"; exit 0 ;;
  --library) [ -n "${2:-}" ] || usage_error "--library takes a community"; library=$2; [ $# = 2 ] || usage_error "--library <community> is its only argument" ;;
  *) usage_error "unknown argument $1" ;;
esac

name=r$(date -u +%m%d%H%M)
lib=${library:-qa_mlib_$name}; int=qa_mint_$name
RUNS=$here/runs/rehearsal; export RUNS
export BACKGROUND_WAIT_CEILING_MS=${BACKGROUND_WAIT_CEILING_MS:-1800000}  # milliseconds; preflight allows 10 to 60 minutes
R=$RUNS
STEPS="preflight deploy library analyze check_analyze decoy interpret check_interpret query summary"
RUN_OF="analyze:analyze-$name interpret:interpret-$name query:query-$name"
[ -z "$library" ] || STEPS="preflight deploy interpret check_interpret query summary"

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
  local f; f=$(last_reply "$1"); [ -n "$f" ] || return 0
  sed '/^\[turns: .*\]$/d' "$f" > "${f%.reply.md}.closing.md"; echo "${f%.reply.md}.closing.md"
}
last_line() { sed '/^\[turns: .*\]$/d' "$1" | sed '/^[[:space:]]*$/d' | tail -1; }
pub() { python3 -c 'import json,sys; print(json.load(open(sys.argv[1])).get(sys.argv[2]) or "")' "$RUNS/$1/rundir/publishing.json" "$2" 2>/dev/null; }
record() { echo "$records/$1/$member/record"; }
analysis() {  # the analysis goal's name, or with `short_name` its short name: analyze's own, or the library's one besides the decoy
  local key=${1:-name}
  if [ -z "$library" ]; then pub "analyze-$name" "$([ "$key" = name ] && echo published_goal_name || echo goal_short_name_default)"; return; fi
  python3 -I - "$(record "$lib")" "$here/decoy/goal.json" "$key" <<'PY'
import json, pathlib, sys
decoy = json.load(open(sys.argv[2]))["artifact"]["name"]
goals = [a for f in pathlib.Path(sys.argv[1]).glob("*.json") for a in [json.load(open(f)).get("artifact", {})]
         if a.get("type") == "ResearchGoal" and a.get("skill") == "symposium-metabolomics"
         and a.get("mode") == "analyze" and a.get("name") != decoy]
if len(goals) == 1:
    print(goals[0].get(sys.argv[3]) or "")
PY
}
analyzed() {  # interpret's prerequisite: analyze published its goal, or --library names the library
  [ -n "$library" ] || reached "analyze-$name"
}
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

summary() {  # what ran, each milestone check, then the verdict line; returns the verdict's status
  local s c out pdf
  say ""; say "REHEARSAL $name: $1"
  # what the watchers and the cleanups stopped, and what the memory guard recorded
  cat "$RUNS"/*/turn*.watch "$R/leftover" 2>/dev/null | grep '^stopped leftover process' | while IFS= read -r s; do say "  $s"; done
  for s in "$RUNS"/*/rundir/memory_guard_*.json; do [ -f "$s" ] && say "  memory guard record: $s"; done
  say "Steps:"
  [ -f "$R/steps" ] && while IFS='|' read -r s c out; do say "  $c  $s  $out"; done < "$R/steps"
  say "Checks:"
  if [ -f "$R/checks" ]; then grep -E '^(PASS|FAIL|NOT FOUND) ' "$R/checks" | sed 's/^/  /' | tee -a "$R/log"; else say "  none ran"; fi
  say "Produced:"
  for c in "$lib" "$int"; do [ -d "$(record "$c")" ] && say "  community $c, on the local data server"; done
  for s in $RUN_OF; do
    out=$(pub "${s#*:}" goal_short_name_default)
    [ -n "$out" ] && say "  ${s#*:}: goal short name $out"
    for pdf in "$RUNS/${s#*:}"/rundir/*.pdf; do [ -f "$pdf" ] && say "  report $pdf"; done
  done
  say "  run folders in $RUNS; every check's detail in $R/checks"
  say "Total cost: \$$(total_cost)"
  if [ -f "$R/unlisted" ]; then say "UNLISTED answers (questions answers.md does not list):"; sed 's/^/  /' "$R/unlisted" | tee -a "$R/log"; fi
  say ""
  out=$(python3 "$reh/verdict.py" --checks "$R/checks" --steps "$R/steps" --hard-stop "${hard_stop:-}" 2>&1); c=$?
  say "VERDICT: $out"
  return $c
}

end() { trap - INT TERM; stop_sessions; summary "$1"; exit "$2"; }
# the rehearsal itself could not go on (a community not founded, a driver script failing): it ends
fail() { hard_stop="the rehearsal could not go on: $*"; result "$step" STOPPED "$*"; end "STOPPED at $step: $*" 1; }
trap 'say ""; say "Stopped by Ctrl-C."; end "STOPPED at ${step:-start} (Ctrl-C)" 130' INT TERM

hard() { hard_stop="$*"; result "$step" STOPPED "hard stop: $*"; end "STOPPED at $step: hard stop: $*" 1; }

# ---- one run: the first prompt, then each stop answered from answers.md, within its budget ----
drive_run() {  # run kind communities first_prompt budget (USD)
  local run=$1 kind=$2 comm=$3 prompt=$4 budget=$5 d=$RUNS/$1 n=1 reply out left
  while :; do
    left=$(python3 -c 'import sys; print(round(float(sys.argv[1]) - float(sys.argv[2]), 2))' "$budget" "$(run_cost "$run")")
    python3 -c 'import sys; sys.exit(0 if float(sys.argv[1]) > 0 else 1)' "$left" \
      || hard "spend: $run spent its budget of \$$budget"
    say "  turn $n of $run (\$$left of its \$$budget budget left), the prompt sent:"; sed 's/^/    | /' "$prompt" | tee -a "$R/log"
    # the watcher's estimate reads about half the real spend, so it is given half of what is left
    MAX_USD=$(python3 -c 'import sys; print(float(sys.argv[1]) / 2)' "$left") COMMUNITY=$comm \
      "$here/drive.sh" "$run" "$n" "$prompt" >> "$R/log" 2>&1 || fail "drive.sh, turn $n of $run"
    reply=$d/turn$(printf %02d "$n").reply.md
    if [ -f "$d/turn$(printf %02d "$n").abort" ]; then
      out=$(cat "$d/turn$(printf %02d "$n").abort"); hard "${out#STOPPED: } ($run, turn $n)"
    fi
    say "  reply: $reply; session \$$(run_cost "$run"), rehearsal \$$(total_cost)"
    case $kind in analyze|interpret)
      if last_line "$reply" | grep -q '^Report file: '; then say "  $run closed: $(last_line "$reply")"; return 0; fi ;;
    esac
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
    analyze) echo "$base Library community: $lib." ;;
    interpret) echo "$base Library community (holds the analysis): $lib. Interpretation community: $int." ;;
    query) echo "Library community: $lib. Interpretation community: $int." ;;
  esac
}

rows() {  # a check's output: its milestone checks, recorded for the summary and the verdict. A
  # check that does not pass is recorded and the rehearsal goes on: checks never stop it
  local label=$1 f=$2 pass fail nf
  pass=$(grep -c '^PASS ' "$f"); fail=$(grep -c '^FAIL ' "$f"); nf=$(grep -c '^NOT FOUND' "$f")
  say "  $label: $pass pass, $fail fail, $nf not found"
  grep -E '^(FAIL|NOT FOUND) ' "$f" | while read -r l; do say "    $l"; done
  { echo "== $label ($f)"; cat "$f"; } >> "$R/checks"
  if [ "$fail" = 0 ] && [ "$nf" = 0 ] && [ "$pass" != 0 ]; then result "$step" PASS "$pass checks pass"
  else result "$step" FAIL "$fail fail, $nf not found ($f)"; fi
}

not_found() {  # a check that could not run: recorded as NOT FOUND, and the rehearsal goes on
  printf 'NOT FOUND  %s\n             NOT FOUND: %s\n' "$1" "$2" > "$3"
}

published() { [ -n "$(pub "$1" published_goal_name)" ]; }  # a run that published its goal

reached() {  # this step's prerequisites, each a run that published its goal; else NOT REACHED
  local r
  for r in "$@"; do
    published "$r" && continue
    result "$step" "NOT REACHED" "$r published no goal"; say "  NOT REACHED: $r published no goal"; return 1
  done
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
  if [ -n "$library" ]; then
    check "$int unused on this machine" "! $sym use | grep -q '\"$int/' && [ ! -e $HOME/.symposium/admin/$int ]"
    check "the library $lib, joined here as $member, holding one analysis by this skill besides the decoy" \
      "$sym sync --user-context $lib/$member && [ -n \"\$(analysis)\" ]"
  else
    check "$lib and $int unused on this machine" "! $sym use | grep -q '_$name/' && [ ! -e $HOME/.symposium/admin/$lib ] && [ ! -e $HOME/.symposium/admin/$int ]"
  fi
  c=$(curl -s -o /dev/null -w '%{http_code}' --max-time 20 -H 'Range: bytes=0-400' \
    'https://gnps2.org/resultfile?task=a9552f8e5018401ba4af91934f916289&file=nf_output/networking/filtered_pairs.tsv')
  check "network access to gnps2.org" "[ '$c' = 206 ]"
  check "BACKGROUND_WAIT_CEILING_MS a whole number from 600000 to 3600000 (10 to 60 minutes)" '[[ $BACKGROUND_WAIT_CEILING_MS =~ ^[1-9][0-9]*$ ]] && (( BACKGROUND_WAIT_CEILING_MS >= 600000 && BACKGROUND_WAIT_CEILING_MS <= 3600000 ))'
  [ $bad = 0 ] || fail "a requirement is missing (above); REHEARSAL.md, \"1. What you need in place\", says how to put each in place"
  result preflight PASS "every requirement in place"
}

empty_qa() {  # the QA folder, emptied but for its Python environment: nothing an earlier run left
  case "$qa" in "$HOME"/dev/qa-?*) ;; *) fail "the QA folder $qa is not under $HOME/dev/qa-*; not emptying it" ;; esac
  mkdir -p "$qa" && find "$qa" -mindepth 1 -maxdepth 1 ! -name .venv -exec rm -rf {} +
}

step_deploy() {
  rm -rf "$skill_home"; mkdir -p "$skill_home"; : > "$skill_home/.rehearsal"
  # only the skill under test, installed from a fresh build, as a user installs a release
  empty_qa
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

# each run's spend budget, in USD: about twice the upper estimate (about()); spent, it is a hard stop
budget() { case $1 in analyze) echo 22 ;; interpret) echo 26 ;; query) echo 4 ;; esac; }

analyze_prompt() { sed "s|<INPUTS>|$qa/input|g; s|<LIBRARY>|$lib|g" "$here/prompt.txt" > "$R/prompt-analyze.md"; }

step_analyze() {
  analyze_prompt
  drive_run "analyze-$name" analyze "$lib,$int" "$R/prompt-analyze.md" "$(budget analyze)"; ran "analyze-$name"
}

step_check_analyze() {
  local d=$RUNS/analyze-$name rc
  sync "$lib"
  python3 "$here/fetch_files.py" --record "$(record "$lib")" --out "$d/files" --user-context "$lib/$member" | tee -a "$R/log" | tail -1
  if python3 "$reh/extract_record.py" --library "$(record "$lib")" --files "$d/files" --run-dir "$d/rundir" \
    --closing "$(closing "analyze-$name")" --approved "$d/approved" \
    --short-name "$(pub "analyze-$name" goal_short_name_default)" --out "$d/facts.json" --per-feature "$d/per-feature.csv" \
    >> "$R/log" 2>&1; then
    python3 "$reh/compare.py" "$d/facts.json" --per-feature "$d/per-feature.csv" --mode analyze > "$d/compare.txt" 2>&1
  else
    not_found "A1-A5 the analysis" "extract_record.py could not read the library's record (see the log)" "$d/compare.txt"
  fi
  rows analyze "$d/compare.txt"
}

step_decoy() {
  local f role
  reached "analyze-$name" || return 0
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
  analyzed || return 0
  found "$int"
  sed "s|<INTERPRETATION>|$int|g" "$here/prompt-interpret.txt" > "$R/prompt-interpret.md"
  drive_run "interpret-$name" interpret "$lib,$int" "$R/prompt-interpret.md" "$(budget interpret)"; ran "interpret-$name"
}

check_interpretation() {  # run, interpretation community
  local run=$1 c=$2 d=$RUNS/$1 a=$RUNS/analyze-$name x
  analyzed && reached "$run" || return 0
  sync "$lib"; sync "$c"
  for x in "$lib" "$c"; do
    python3 "$here/fetch_files.py" --record "$(record "$x")" --out "$d/allfiles" --user-context "$x/$member" | tee -a "$R/log" | tail -1
  done
  if python3 "$reh/extract_record.py" --library "$(record "$lib")" --interpretation "$(record "$c")" \
    --analysis-goal "$(analysis)" \
    --files "$d/allfiles" --run-dir "$a/rundir" --run-dir "$d/rundir" \
    --closing "$(closing "analyze-$name")" --approved "$a/approved" --approved "$d/approved" \
    --short-name "$(analysis short_name)" --out "$d/facts.json" --per-feature "$d/per-feature.csv" \
    >> "$R/log" 2>&1; then
    # I6: the gold run's central conclusions, judged by meaning; without its verdict I6 is NOT FOUND
    python3 "$reh/judge.py" "$d/facts.json" --out "$d/conclusions.json" >> "$R/log" 2>&1
    python3 "$reh/compare.py" "$d/facts.json" --per-feature "$d/per-feature.csv" --mode interpret \
      --conclusions "$d/conclusions.json" > "$d/compare.txt" 2>&1
  else
    not_found "I1-I6 the interpretation" "extract_record.py could not read the records (see the log)" "$d/compare.txt"
  fi
  rows "$run" "$d/compare.txt"
}

step_check_interpret() { check_interpretation "interpret-$name" "$int"; }

query_run() {  # run, prompt file, then check_query's sources
  local run=$1 prompt=$2 d=$RUNS/$1; shift 2
  drive_run "$run" query "$lib,$int" "$prompt" "$(budget query)"
  sync "$lib"; sync "$int"
  python3 "$reh/check_query.py" --reply "$(closing "$run")" --since "$(cat "$d/since")" "$@" > "$d/check.txt" 2>&1 \
    || grep -qE '^(PASS|FAIL|NOT FOUND) ' "$d/check.txt" \
    || not_found "Q1 the answer" "check_query.py could not run (see $d/check.txt)" "$d/check.txt"
  rows "$run" "$d/check.txt"
}

step_query() {
  analyzed && reached "interpret-$name" || return 0
  sed "s|<LIBRARY>|$lib|g; s|<INTERPRETATION>|$int|g" "$here/prompt-query.txt" > "$R/prompt-query.md"
  query_run "query-$name" "$R/prompt-query.md" --source "$lib:$(analysis)" --source "$int"
}

step_summary() {  # G1: every session on the chosen model; nothing forbidden touched
  python3 "$reh/integrity.py" --runs "$RUNS" --model "${MODEL:-claude-sonnet-5-5}" \
    --forbid "$here,$(cd "$skill_repo/.." && pwd),$HOME/.claude/plans" > "$R/integrity.txt" 2>&1
  rows integrity "$R/integrity.txt"
}

about() {  # what each step does, with its estimate
  case $1 in
    preflight) echo "check what the rehearsal needs" ;;
    deploy) echo "clean the skill's run folders; empty the QA folder $qa but for its .venv; install a fresh build there with make deploy-local, its Python environment and its inputs" ;;
    library) echo "found the library community $lib" ;;
    analyze) echo "the GNPS2 task into $lib, each stop answered (about \$7–11, 1–1.5 h; budget \$$(budget analyze))" ;;
    check_analyze) echo "check the analysis against the gold run" ;;
    decoy) echo "add a decoy analysis goal to $lib" ;;
    interpret) echo "found $int and interpret the analysis into it (about \$10–13, 1.5–3 h; budget \$$(budget interpret))" ;;
    check_interpret) echo "check the interpretation against the gold run" ;;
    query) echo "query the analysis and the interpretation (about \$1–2; budget \$$(budget query))" ;;
    summary) echo "the integrity check, every check's result, and the verdict" ;;
  esac
}

total=$(echo $STEPS | wc -w | tr -d ' ')
say "Rehearsal $name of symposium-metabolomics: library $lib, interpretation $int; on $server."
say "It runs unattended; Ctrl-C stops it. Its log and run folders are in $R."
say "Steps: $STEPS"
say "Estimate for the whole rehearsal: about \$28–42, 3.5–5 h."
i=0
for step in $STEPS; do
  i=$((i + 1))
  rule "$i" "$total" "$step"
  "step_$step"
  sweep_left
done
trap - INT TERM; stop_sessions
summary "every step that could run, ran"; exit $?
