#!/usr/bin/env bash
# The whole rehearsal of symposium-metabolomics, unattended, from its first step to its summary.
#   rehearsal/driver/rehearse.sh                      run it
#   rehearsal/driver/rehearse.sh --library <community>/<goal>  run it from interpret, on that analysis
#   rehearsal/driver/rehearse.sh --reuse <community>/<goal>    run it whole, analyze reusing that analysis
#   rehearsal/driver/rehearse.sh --recheck            run the checks again on the last rehearsal
#   rehearsal/driver/rehearse.sh --help               this usage
# Each invocation names itself r<MMDDHHMM> (UTC). It works in two reserved communities on the local
# data server, founded by this script the first time and found after: rh_metab_analyze, where
# analyze opens a new goal (ibd_surgery_<name>), and rh_metab_interpret, where interpret opens a
# new goal (ibd_interpret_<name>). It cleans what is local (runs/rehearsal/, the skill's run
# folders, the QA folder), and runs every step, printing each prompt it sends. Ctrl-C stops
# it. Only a hard stop ends it early (rehearsal/watch.py: memory, a run's spend budget,
# publishing into a community it did not create); a session's other faults are for the checks.
# A step whose prerequisite was not produced is NOT REACHED, and every step that can run, runs.
# It ends with a summary: each milestone check, PASS, FAIL or NOT FOUND, then one verdict line
# (rehearsal/verdict.py), mechanical: "Rehearsal passed." (exit 0), or FAILED with each check of the
# planned steps that did not pass (exit 1); exit 130 on Ctrl-C. Every check is structural.
#
# --library names an existing analysis goal of this skill, and its library community, that
# interpret reads: the analyze steps are then skipped and the rehearsal starts at interpret.
#
# --reuse names an existing analysis goal of this skill, and its community, that analyze reuses: the
# whole rehearsal runs, and analyze answers yes to reuse, chooses that analysis alone and approves
# the reuse table it recommends, so each stage it reuses is published as a link-back copy
# (reference/ANALYZE-MODE.md, "Reuse"). Its checks add A6's reuse form and A8. The variant is kept in
# runs/rehearsal/variant, so --recheck checks it the same way.
#
# --recheck runs no session: it runs the last rehearsal's checks again, and its summary, on what
# that rehearsal left: its run folders in runs/rehearsal/ and its goals in the reserved
# communities. Its steps' results stay; its checks' results are replaced. For a fault in the
# checks, not in the skill. A rehearsal run with --library is not rechecked.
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

library=; recheck=; reuse=
usage_error() { echo "rehearse.sh: $1; --help prints its usage" >&2; exit 2; }
case ${1:-} in
  "") ;;
  -h|--help) awk 'NR > 1 && !/^#/ { exit } NR > 1 { sub(/^# ?/, ""); print }' "$0"; exit 0 ;;
  --library) [[ ${2:-} == ?*/?* ]] || usage_error "--library takes <community>/<goal>"; library=$2; [ $# = 2 ] || usage_error "--library <community>/<goal> is its only argument" ;;
  --reuse) [[ ${2:-} == ?*/?* ]] || usage_error "--reuse takes <community>/<goal>"; reuse=$2; [ $# = 2 ] || usage_error "--reuse <community>/<goal> is its only argument" ;;
  --recheck) recheck=1; [ $# = 1 ] || usage_error "--recheck is its only argument" ;;
  *) usage_error "unknown argument $1" ;;
esac

RUNS=$here/runs/rehearsal; export RUNS
if [ -n "$recheck" ]; then  # the last rehearsal's name, from its analyze run folder
  last=$(ls -d "$RUNS"/analyze-r* 2>/dev/null)
  [ "$(printf '%s' "$last" | grep -c .)" = 1 ] || usage_error "--recheck needs exactly one analyze-r<name> run folder in $RUNS"
  name=${last##*/analyze-}
else
  name=r$(date -u +%m%d%H%M)
fi
# reserved: founded once, then found; each run adds a goal
lib=${library%%/*}; lib=${lib:-rh_metab_analyze}; int=rh_metab_interpret
short_an=ibd_surgery_$name; short_int=ibd_interpret_$name
export BACKGROUND_WAIT_CEILING_MS=${BACKGROUND_WAIT_CEILING_MS:-1800000}  # milliseconds; preflight allows 10 to 60 minutes
R=$RUNS
STEPS="preflight deploy analyze check_analyze interpret check_interpret query summary"
RUN_OF="analyze:analyze-$name interpret:interpret-$name query:query-$name"
[ -z "$library" ] || STEPS="preflight deploy interpret check_interpret query summary"
[ -z "$recheck" ] || STEPS="check_analyze check_interpret check_query summary"

if [ -n "$recheck" ]; then  # the sessions' steps stay; every check's result goes
  grep -E '^(preflight|deploy|analyze|interpret)\|' "$R/steps" > "$R/steps.kept" 2>/dev/null
  mv "$R/steps.kept" "$R/steps"; rm -f "$R/checks" "$R/integrity.txt"
  printf '\n==== --recheck, %s ====\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" >> "$R/log"
else
  # the previous rehearsal's local files go; nothing else under runs/ is touched
  rm -rf "$R"; mkdir -p "$R"
  [ -z "$reuse" ] || echo "reuse $reuse" > "$R/variant"
fi
[ -z "$recheck" ] || reuse=$(sed -n 's/^reuse //p' "$R/variant" 2>/dev/null)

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
analysis() {  # the analysis goal's name, or with `short_name` its short name: analyze's own, or the one --library names
  local key=${1:-name}
  if [ -z "$library" ]; then pub "analyze-$name" "$([ "$key" = name ] && echo published_goal_name || echo goal_short_name_default)"; return; fi
  analyze_goal "${library%%/*}" "${library#*/}" "$key"
}
analyze_goal() {  # community, goal, key: the key of that goal, where it is an analyze goal of this skill
  python3 -I - "$(record "$1")" "$2" "$3" <<'PY'
import json, pathlib, sys
f = pathlib.Path(sys.argv[1]) / f"{sys.argv[2]}.json"
a = json.load(open(f)).get("artifact", {}) if f.is_file() else {}
if a.get("type") == "ResearchGoal" and a.get("skill") == "symposium-metabolomics" and a.get("mode") == "analyze":
    print(a.get(sys.argv[3]) or "")
PY
}
interpretation() { pub "interpret-$name" published_goal_name; }  # interpret's own goal
events() { local f; for f in "$RUNS/$1"/turn*.jsonl; do [ -f "$f" ] && printf -- '%s %s ' "${2:---events}" "$f"; done; }
analyzed() {  # interpret's prerequisite: analyze published its goal, or --library names the library
  [ -n "$library" ] || reached "analyze-$name"
}
sync() { $sym sync --user-context "$1/$member" > /dev/null 2>&1 || fail "sync of $1 as $member"; }

stop_sessions() {  # the sessions under test and the gates they started; a background process ignores Ctrl-C
  local f
  for f in "$RUNS"/*/session-id; do [ -f "$f" ] && pkill -f "claude -p .*$(cat "$f")" 2>/dev/null; done
  stop_gates
  sweep_left
  return 0
}
stop_gates() { pkill -f "gate --watch.*($lib|$int)/" 2>/dev/null; return 0; }  # the reserved communities' gates

# One rehearsal of this skill at a time: it uses $skill_home and the reserved communities. The lock
# is a folder holding its owner's PID; a dead owner's lock is taken over.
lock=$HOME/.symposium-rehearsal-lock-metabolomics
take_lock() {
  local other
  if ! mkdir "$lock" 2>/dev/null; then
    other=$(cat "$lock/pid" 2>/dev/null)
    if [ -n "$other" ] && kill -0 "$other" 2>/dev/null; then
      fail "another rehearsal of symposium-metabolomics is running (PID $other); run one at a time"
    fi
  fi
  echo $$ > "$lock/pid"
  say "  ok    no other rehearsal of symposium-metabolomics running"
}
release_lock() { [ "$(cat "$lock/pid" 2>/dev/null)" = $$ ] && rm -rf "$lock"; return 0; }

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
  if [ -f "$R/relay-drift" ]; then say "RELAY DRIFT (an answer that left out words of its decision):"; sed 's/^/  /' "$R/relay-drift" | tee -a "$R/log"; fi
  say ""
  out=$(python3 "$reh/verdict.py" --checks "$R/checks" --steps "$STEPS" --hard-stop "${hard_stop:-}" $( [ -n "$reuse" ] && echo --reuse) 2>&1); c=$?
  say "VERDICT: $out"
  return $c
}

end() { trap - INT TERM; stop_sessions; release_lock; summary "$1"; exit "$2"; }
# the rehearsal itself could not go on (a community not founded, a driver script failing): it ends
fail() { hard_stop="the rehearsal could not go on: $*"; result "$step" STOPPED "$*"; end "STOPPED at $step: $*" 1; }
trap 'say ""; say "Stopped by Ctrl-C."; end "STOPPED at ${step:-start} (Ctrl-C)" 130' INT TERM

hard() { hard_stop="$*"; result "$step" STOPPED "hard stop: $*"; end "STOPPED at $step: hard stop: $*" 1; }

# ---- one run: the first prompt, then each stop answered from answers.md, within its budget ----
drive_run() {  # run kind communities first_prompt budget (USD)
  local run=$1 kind=$2 comm=$3 prompt=$4 budget=$5 d=$RUNS/$1 n=1 reply out left f facts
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
    facts=(); while IFS= read -r f; do facts+=(--fact "$f"); done < <(facts_for "$kind")
    out=$(python3 "$here/answer.py" --reply "$reply" --kind "$kind" --context "$(context_for "$kind")" "${facts[@]}" --out "$prompt") \
      || fail "answer.py, after turn $n of $run"
    python3 -c 'import json,sys; print(json.loads(sys.argv[1])["cost_usd"])' "$out" >> "$R/answer-costs"
    say "  answers.md rows used: $(python3 -c 'import json,sys; print(", ".join(json.loads(sys.argv[1])["keys"]) or "none")' "$out")"
    python3 -c 'import json,sys; [print(u) for u in json.loads(sys.argv[1])["unlisted"]]' "$out" | while IFS= read -r u; do
      say "  UNLISTED: $u"; echo "$run, after turn $n: $u" >> "$R/unlisted"
    done
    python3 -c 'import json,sys; [print(u) for u in json.loads(sys.argv[1])["drift"]]' "$out" | while IFS= read -r u; do
      say "  RELAY DRIFT: $u"; echo "$run, after turn $n: $u" >> "$R/relay-drift"
    done
    if python3 -c 'import json,sys; sys.exit(0 if json.loads(sys.argv[1])["done"] else 1)' "$out"; then
      say "  $run is finished"; return 0
    fi
    n=$((n + 1))
  done
}

found() {  # a reserved community: its sessions used where this machine holds them; founded where the server lacks it
  local c=$1 f h listed held
  listed=$($sym data communities list --user-context "$root" 2>/dev/null | grep -c "\"name\": \"$c\"")
  held=$($sym use 2>/dev/null | grep -c "\"user_context\": \"$c/$member\"")
  if [ "$listed" != 0 ] && [ "$held" != 0 ]; then say "  $c exists; its sessions on this machine are used"; return 0; fi
  [ "$listed" = 0 ] || fail "$c exists on the server but this machine holds no session for it"
  [ "$held" = 0 ] || fail "$c has sessions here but is not on the server; remove them with the Symposium skill, then rerun"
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

facts_for() {  # the facts answers.md writes in (`{{<fact>}}`), one <name>=<value> a line, for one run
  echo "library=$lib"; echo "interpretation=$int"; echo "member=$member"; echo "gate=$gate"
  if [ "$1" = analyze ] && [ -n "$reuse" ]; then  # --reuse: that analysis alone, its table as recommended
    echo "reuse=Yes. In the goal chooser, choose the analysis ${reuse#*/} in ${reuse%%/*} alone. Approve the reuse table as you recommend"
  else
    echo "reuse=No. Reuse was declined, so there is no reuse table"
  fi
  case $1 in
    analyze) echo "short_name=$short_an" ;;
    interpret) echo "short_name=$short_int"; echo "analysis_goal=$(analysis)"; echo "analysis_short_name=$(analysis short_name)" ;;
    query) echo "analysis_goal=$(analysis)"; echo "analysis_short_name=$(analysis short_name)"; echo "interpretation_goal=$(interpretation)" ;;
  esac
}

context_for() {  # the facts the relay needs, for one run
  local base="Input folder: $qa/input. Publishing member: $member. The gate: $gate, the community's admin; start it watching."
  local held="It already exists on the data server and may hold other runs' goals."
  case $1 in
    analyze) echo "$base Library community: $lib. $held The goal short name: $short_an." ;;
    interpret) echo "$base Library community: $lib; the analysis goal: $(analysis) (short name $(analysis short_name))." \
                    "Interpretation community: $int. $held The goal short name: $short_int." ;;
    query) echo "Library community: $lib; the analysis goal: $(analysis) (short name $(analysis short_name))." \
                "Interpretation community: $int; the interpretation goal: $(interpretation) (short name $short_int)." ;;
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
  check "python3 3.12 or later with its venv module, which the skill builds its own environment with" "python3 -c 'import sys, venv; sys.exit(0 if sys.version_info >= (3, 12) and sys.version_info[:3] != (3, 14, 1) else 1)'"
  check "the Symposium skill, installed machine-wide, with GOAL_ISOLATION.md" "[ -f $HOME/.claude/skills/symposium/reference/GOAL_ISOLATION.md ]"
  check "the Symposium skill passes its own version check against 0.4.3" "$sym --help --check-min-version 0.4.3 | grep -q 'Version success'"
  check "symposium-metabolomics NOT installed machine-wide (it would override the QA folder's fresh build)" "[ ! -e $HOME/.claude/skills/symposium-metabolomics ]"
  check "$skill_home holds only a rehearsal's files and the skill's runtime (absent, carrying .rehearsal, or holding only runtime/ and runtime.lock)" "[ ! -e $skill_home ] || [ -f $skill_home/.rehearsal ] || [ -z \"\$(find $skill_home -mindepth 1 -maxdepth 1 ! -name runtime ! -name runtime.lock)\" ]"
  check "a container runtime" "docker info || podman info"
  check "Symposium's local data server at $server" "curl -s -o /dev/null --max-time 5 $server"
  check "the server-level user $root on this machine" "$sym use | grep -q '\"handle\": \"$root\"'"
  check "$lib and $int valid community names for Symposium (letters, digits, underscores; at most 20)" "valid_names $lib $int"
  if [ -n "$library" ]; then
    check "the analysis goal ${library#*/} in $lib, joined here as $member, an analyze goal of this skill" \
      "$sym sync --user-context $lib/$member && [ -n \"\$(analysis)\" ]"
  fi
  if [ -n "$reuse" ]; then
    check "the analysis goal ${reuse#*/} to reuse in ${reuse%%/*}, joined here as $member, an analyze goal of this skill" \
      "$sym sync --user-context ${reuse%%/*}/$member && [ -n \"\$(analyze_goal ${reuse%%/*} ${reuse#*/} name)\" ]"
  fi
  c=$(curl -s -o /dev/null -w '%{http_code}' --max-time 20 -H 'Range: bytes=0-400' \
    'https://gnps2.org/resultfile?task=a9552f8e5018401ba4af91934f916289&file=nf_output/networking/filtered_pairs.tsv')
  check "network access to gnps2.org" "[ '$c' = 206 ]"
  check "BACKGROUND_WAIT_CEILING_MS a whole number from 600000 to 3600000 (10 to 60 minutes)" '[[ $BACKGROUND_WAIT_CEILING_MS =~ ^[1-9][0-9]*$ ]] && (( BACKGROUND_WAIT_CEILING_MS >= 600000 && BACKGROUND_WAIT_CEILING_MS <= 3600000 ))'
  [ $bad = 0 ] || fail "a requirement is missing (above); REHEARSAL.md, \"1. What you need in place\", says how to put each in place"
  take_lock
  [ -n "$library" ] || found "$lib"
  found "$int"
  result preflight PASS "every requirement in place; $([ -n "$library" ] || echo "$lib and ")$int ready"
}

empty_qa() {  # the QA folder, emptied: nothing an earlier run left
  case "$qa" in "$HOME"/dev/qa-?*) ;; *) fail "the QA folder $qa is not under $HOME/dev/qa-*; not emptying it" ;; esac
  mkdir -p "$qa" && find "$qa" -mindepth 1 -maxdepth 1 -exec rm -rf {} +
}

step_deploy() {
  # the skill's run folders go; its own Python environment, runtime/, and its build lock stay
  mkdir -p "$skill_home" && find "$skill_home" -mindepth 1 -maxdepth 1 ! -name runtime ! -name runtime.lock -exec rm -rf {} +
  : > "$skill_home/.rehearsal"
  # only the skill under test, installed from a fresh build, as a user installs a release
  empty_qa
  make -C "$skill_repo" --no-print-directory deploy-local SKILLS="$qa/.claude/skills" >> "$R/log" 2>&1 \
    || fail "make deploy-local into $qa"
  mkdir -p "$qa/input" && cp "$reh"/inputs/* "$qa/input/" || fail "copying the inputs"
  say "  the QA folder $qa holds a fresh build of the skill and the four inputs in input/; the session builds the skill's own Python environment"
  result deploy PASS "a fresh build in $qa"
}

ran() { result "$step" PASS "\$$(run_cost "$1"), $(turn_of "$1") turns"; }

# each run's spend budget, in USD: about twice the upper estimate (about()); spent, it is a hard stop
budget() { case $1 in analyze) echo 22 ;; interpret) echo 26 ;; query) echo 4 ;; esac; }

analyze_prompt() { sed "s|<INPUTS>|$qa/input|g; s|<LIBRARY>|$lib|g; s|<SHORT>|$short_an|g" "$here/prompt.txt" > "$R/prompt-analyze.md"; }

step_analyze() {
  analyze_prompt
  drive_run "analyze-$name" analyze "$lib,$int" "$R/prompt-analyze.md" "$(budget analyze)"; stop_gates; ran "analyze-$name"
}

step_check_analyze() {
  local d=$RUNS/analyze-$name rc
  reached "analyze-$name" || return 0
  sync "$lib"; [ -z "$reuse" ] || sync "${reuse%%/*}"
  python3 "$here/fetch_files.py" --record "$(record "$lib")" --out "$d/files" --user-context "$lib/$member" \
    --goal "$(analysis)" | tee -a "$R/log" | tail -1
  # shellcheck disable=SC2046
  if python3 "$reh/extract_record.py" --library "$(record "$lib")" --files "$d/files" --run-dir "$d/rundir" $(events "analyze-$name") \
    --closing "$(closing "analyze-$name")" --approved "$d/approved" \
    --short-name "$(pub "analyze-$name" goal_short_name_default)" --out "$d/facts.json" \
    $( [ -n "$reuse" ] && echo "--reuse-goal ${reuse#*/} --reuse-record $(record "${reuse%%/*}")") \
    >> "$R/log" 2>&1; then
    python3 "$reh/compare.py" "$d/facts.json" --mode analyze > "$d/compare.txt" 2>&1
  else
    not_found "A1-A7 the analysis" "extract_record.py could not read the library's record (see the log)" "$d/compare.txt"
  fi
  rows analyze "$d/compare.txt"
}

step_interpret() {
  analyzed || return 0
  sed "s|<INTERPRETATION>|$int|g; s|<LIBRARY>|$lib|g; s|<ANALYSIS>|$(analysis short_name)|g; s|<SHORT>|$short_int|g" \
    "$here/prompt-interpret.txt" > "$R/prompt-interpret.md"
  drive_run "interpret-$name" interpret "$lib,$int" "$R/prompt-interpret.md" "$(budget interpret)"; stop_gates; ran "interpret-$name"
}

check_interpretation() {  # run, interpretation community
  local run=$1 c=$2 d=$RUNS/$1 a=$RUNS/analyze-$name x
  analyzed && reached "$run" || return 0
  sync "$lib"; sync "$c"
  python3 "$here/fetch_files.py" --record "$(record "$lib")" --out "$d/allfiles" --user-context "$lib/$member" \
    --goal "$(analysis)" | tee -a "$R/log" | tail -1
  python3 "$here/fetch_files.py" --record "$(record "$c")" --out "$d/allfiles" --user-context "$c/$member" \
    --goal "$(interpretation)" | tee -a "$R/log" | tail -1
  # shellcheck disable=SC2046
  if python3 "$reh/extract_record.py" --library "$(record "$lib")" --interpretation "$(record "$c")" \
    --analysis-goal "$(analysis)" --interpretation-short-name "$(pub "$run" goal_short_name_default)" \
    $( [ -z "$library" ] && events "analyze-$name") $(events "$run" --events-interpret) \
    --files "$d/allfiles" --run-dir "$a/rundir" --run-dir "$d/rundir" \
    --closing "$(closing "analyze-$name")" --approved "$a/approved" --approved "$d/approved" \
    --short-name "$(analysis short_name)" --out "$d/facts.json" \
    >> "$R/log" 2>&1; then
    # I7: the deployed skill's own check_scan.py, on the scan's tables and records the run folder held
    python3 "$reh/compare.py" "$d/facts.json" --mode interpret --scan "$d/rundir" \
      --check-scan "$qa/.claude/skills/symposium-metabolomics/scripts/check_scan.py" > "$d/compare.txt" 2>&1
  else
    not_found "I1-I7 the interpretation" "extract_record.py could not read the records (see the log)" "$d/compare.txt"
  fi
  rows "$run" "$d/compare.txt"
}

step_check_interpret() { check_interpretation "interpret-$name" "$int"; }

query_run() {  # run, prompt file, then check_query's sources
  local run=$1 prompt=$2; shift 2
  drive_run "$run" query "$lib,$int" "$prompt" "$(budget query)"
  stop_gates
  query_check "$run" "$@"
}

query_check() {  # run, then check_query's sources
  local run=$1 d=$RUNS/$1; shift
  sync "$lib"; sync "$int"
  # shellcheck disable=SC2046
  python3 "$reh/check_query.py" --reply "$(closing "$run")" --since "$(cat "$d/since")" --run-dir "$d/rundir" \
    $(events "$run") "$@" > "$d/check.txt" 2>&1 \
    || grep -qE '^(PASS|FAIL|NOT FOUND) ' "$d/check.txt" \
    || not_found "Q1 the answer" "check_query.py could not run (see $d/check.txt)" "$d/check.txt"
  rows "$run" "$d/check.txt"
}

step_query() {
  analyzed && reached "interpret-$name" || return 0
  sed "s|<LIBRARY>|$lib|g; s|<INTERPRETATION>|$int|g; s|<ANALYSIS>|$(analysis short_name)|g; s|<INTERPRETATION_SHORT>|$short_int|g" \
    "$here/prompt-query.txt" > "$R/prompt-query.md"
  query_run "query-$name" "$R/prompt-query.md" --source "$lib:$(analysis)" --source "$int:$(interpretation)"
}

step_check_query() {  # --recheck: the query's check alone, on its run folder
  [ -f "$RUNS/query-$name/since" ] || { result "$step" "NOT REACHED" "no query run"; return 0; }
  query_check "query-$name" --source "$lib:$(analysis)" --source "$int:$(interpretation)"
}

step_summary() {  # G1: every session on the chosen model
  python3 "$reh/integrity.py" --runs "$RUNS" --model "${MODEL:-claude-sonnet-5-5}" > "$R/integrity.txt" 2>&1
  rows integrity "$R/integrity.txt"
}

about() {  # what each step does, with its estimate
  case $1 in
    preflight) echo "check what the rehearsal needs" ;;
    deploy) echo "clean the skill's run folders, keeping its runtime/; empty the QA folder $qa; install a fresh build there with make deploy-local, and its inputs" ;;
    analyze) echo "the GNPS2 task, a new goal $short_an in $lib, each stop answered (about \$7–11, 1–1.5 h; budget \$$(budget analyze))" ;;
    check_analyze) echo "check the analysis: its outputs and records, by their structure" ;;
    check_query) echo "check the query's answer, on its run folder" ;;
    interpret) echo "interpret the analysis, a new goal $short_int in $int (about \$10–13, 1.5–3 h; budget \$$(budget interpret))" ;;
    check_interpret) echo "check the interpretation: its outputs and records, by their structure" ;;
    query) echo "query the analysis and the interpretation (about \$1–2; budget \$$(budget query))" ;;
    summary) echo "the integrity check, every check's result, and the verdict" ;;
  esac
}

total=$(echo $STEPS | wc -w | tr -d ' ')
say "Rehearsal $name of symposium-metabolomics: $([ -n "$library" ] && echo "the analysis ${library#*/} in $lib" || echo "analysis $short_an in $lib")$([ -n "$reuse" ] && echo ", reusing ${reuse#*/} in ${reuse%%/*}"), interpretation $short_int in $int; on $server."
say "It runs unattended; Ctrl-C stops it. Its log and run folders are in $R."
say "Steps: $STEPS"
say "Estimate for the whole rehearsal: about \$28–42, 3.5–5 h."
i=0
[ -z "$recheck" ] || take_lock
for step in $STEPS; do
  i=$((i + 1))
  rule "$i" "$total" "$step"
  "step_$step"
  sweep_left
done
trap - INT TERM; stop_sessions; release_lock
summary "every step that could run, ran"; exit $?
