#!/usr/bin/env bash
# The whole rehearsal of symposium-curate-data, unattended, from its first step to its summary.
#   rehearsal/driver/rehearse.sh          run it
#   rehearsal/driver/rehearse.sh --help   this usage
# Each invocation names itself r<MMDDHHMM> (UTC); its sessions found new communities on the local
# data server (qa_cka_<name>, qa_cur_<name>). It cleans what is local (runs/rehearsal/,
# the skill's run folders, the QA folder) and runs every step, printing each prompt it sends.
# Ctrl-C stops it. It ends with a summary: PASSED (exit 0), FAILED (exit 1), or stopped (exit 130).
#
# The settings drive.sh reads (MODEL, QA, MAX_USD, MAX_MINUTES) pass through. SYMPOSIUM names the
# Symposium command; SERVER_HANDLE the server-level user (default qametabroot).
set -u
here=$(cd "$(dirname "$0")" && pwd)
skill_repo=${SKILL_REPO:-$(cd "$here/../.." && pwd)}
reh=$skill_repo/rehearsal
qa=${QA:-$HOME/dev/qa-curate}
sym=${SYMPOSIUM:-python3 $HOME/.claude/skills/symposium/scripts/main.py}
root=${SERVER_HANDLE:-qametabroot}
server=http://127.0.0.1:8790
member=qa_member; gate=qa_gate
records=${RECORDS:-$HOME/.symposium/member}
skill_home=$HOME/.symposium-curate-data
SYMPOSIUM=$sym; export SYMPOSIUM

case ${1:-} in
  "") ;;
  -h|--help) awk 'NR > 1 && !/^#/ { exit } NR > 1 { sub(/^# ?/, ""); print }' "$0"; exit 0 ;;
  *) echo "rehearse.sh takes no arguments; --help prints its usage" >&2; exit 2 ;;
esac

name=r$(date -u +%m%d%H%M)
ka=qa_cka_$name; c1=qa_cur_$name
RUNS=$here/runs/rehearsal; export RUNS
R=$RUNS
STEPS="preflight deploy curate_ka curate_1 summary"
RUN_OF="curate_ka:curate-ka-$name curate_1:curate-1-$name"

# the previous rehearsal's local files go; nothing else under runs/ is touched
rm -rf "$R"; mkdir -p "$R"

say() { printf '%s\n' "$*" | tee -a "$R/log"; }
rule() { say ""; say "== [$1/$2] $3: $(about "$3") =="; }
result() { echo "$1|$2|$3" >> "$R/steps"; }  # step, PASS or FAIL, what it showed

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
pub() { python3 -c 'import json,sys; print(json.load(open(sys.argv[1])).get(sys.argv[2]) or "")' "$RUNS/$1/rundir/publishing.json" "$2" 2>/dev/null; }
record() { echo "$records/$1/$member/record"; }

stop_sessions() {  # the sessions under test and the gates they started; a background process ignores Ctrl-C
  local f
  for f in "$RUNS"/*/session-id; do [ -f "$f" ] && pkill -f "claude -p .*$(cat "$f")" 2>/dev/null; done
  pkill -f "gate --watch.*qa_[a-z_]*_$name/" 2>/dev/null
  return 0
}

summary() {  # outcome: PASSED, or what ended the rehearsal
  local s c out
  say ""; say "REHEARSAL $name: $1"
  [ -f "$R/steps" ] && while IFS='|' read -r s c out; do say "  $c  $s  $out"; done < "$R/steps"
  say "Produced:"
  for c in "$ka" "$c1"; do [ -d "$(record "$c")" ] && say "  community $c, on the local data server"; done
  for s in $RUN_OF; do
    out=$(pub "${s#*:}" goal_short_name_default)
    [ -n "$out" ] && say "  ${s#*:}: goal short name $out"
  done
  say "  run folders in $RUNS"
  say "Total cost: \$$(total_cost)"
  say "Judged rows to read, against REHEARSAL.md:"
  [ -f "$R/judged" ] && sed 's/^/  /' "$R/judged" | tee -a "$R/log" || say "  none reached"
  if [ -f "$R/unlisted" ]; then say "UNLISTED answers (questions answers.md does not list):"; sed 's/^/  /' "$R/unlisted" | tee -a "$R/log"; fi
}

end() { trap - INT TERM; stop_sessions; summary "$1"; exit "$2"; }
fail() { result "$step" FAIL "$*"; end "FAILED at $step: $*" 1; }
trap 'say ""; say "Stopped by Ctrl-C."; end "STOPPED at ${step:-start} (Ctrl-C)" 130' INT TERM

context_for() {  # the facts the relay needs, for one run: its community
  echo "The community: a new community, $1, on the Symposium data server on this machine ($server;" \
       "its server-level user is $root, already set up here). Its admin handle is $gate, who runs the" \
       "gate on this machine; its member handle is $member, who publishes."
}

# ---- one run: the first prompt, then each stop answered from answers.md ----
drive_run() {  # run community first_prompt max_turns hypothesis [known_answer]
  local run=$1 comm=$2 prompt=$3 max=$4 hyp=$5 known=${6:-} d=$RUNS/$1 n=1 reply out rc t
  while :; do
    t=$(printf %02d "$n")
    say "  turn $n of $run, the prompt sent:"; sed 's/^/    | /' "$prompt" | tee -a "$R/log"
    COMMUNITY=$comm HYPOTHESIS=$hyp KNOWN_ANSWER=$known "$here/drive.sh" "$run" "$n" "$prompt" >> "$R/log" 2>&1; rc=$?
    case $rc in
      0) ;;
      4) [ -f "$d/turn$t.check" ] && grep -v '^PASS' "$d/turn$t.check" | head -20 | while read -r l; do say "    $l"; done
         fail "turn $n of $run: a row failed or the watcher stopped the session ($d/turn$t.check, $d/turn$t.watch)" ;;
      5) fail "turn $n of $run: the record sync failed ($d/turn$t.sync)" ;;
      *) fail "drive.sh, turn $n of $run (exit $rc)" ;;
    esac
    reply=$d/turn$t.reply.md
    say "  reply: $reply; session \$$(run_cost "$run"), rehearsal \$$(total_cost)"
    [ "$n" -ge "$max" ] && fail "$run reached its turn limit, $max turns, without finishing"
    prompt=$d/p$(printf %02d $((n + 1))).md
    out=$(python3 "$here/answer.py" --reply "$reply" --kind curate --context "$(context_for "$comm")" --out "$prompt") \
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

final_check() {  # run community hypothesis [known_answer]: every exact row, over the whole run
  local run=$1 comm=$2 hyp=$3 known=${4:-} d=$RUNS/$1 f rc
  local ev=() ; for f in "$d"/turn*.jsonl; do ev+=(--events "$f"); done
  $sym sync --user-context "$comm/$member" > /dev/null 2>&1 || fail "sync of $comm as $member"
  python3 -I "$reh/check_run.py" "${ev[@]}" --run-dir "$d/rundir" --record "$(record "$comm")" --hypothesis "$hyp" \
    ${known:+--known-answer "$known"} $( [ -f "$d/approved-turn" ] && echo --approved-turn "$(cat "$d/approved-turn")" ) \
    > "$d/check.txt" 2>&1; rc=$?
  say "  $run: $(grep -c '^PASS' "$d/check.txt") rows pass, $(grep -c '^FAIL' "$d/check.txt") fail"
  grep -A1 '^FAIL' "$d/check.txt" | head -20 | while read -r l; do say "    $l"; done
  echo "$run: the facets, the scale asked, the traversal's three directions, each row's Note naming its link, the access ladder; read in $d/turn*.reply.md" >> "$R/judged"
  [ $rc = 0 ] || fail "$run rows failed (above; $d/check.txt)"
  result "$step" PASS "\$$(run_cost "$run"), $(turn_of "$run") turns, $(grep -c '^PASS' "$d/check.txt") rows pass"
}

valid_names() {  # each community name as Symposium takes one: letters, digits and underscores, at most 20
  local c
  for c in "$@"; do printf '%s' "$c" | grep -Eq '^[A-Za-z0-9_]{1,20}$' || return 1; done
}

# ---- the steps ----
step_preflight() {
  local bad=0
  check() { if eval "$2" > /dev/null 2>&1; then say "  ok    $1"; else say "  FAIL  $1"; bad=1; fi; }
  check "an agent CLI that runs a skill headless and records its events (this driver supports Claude Code, 'claude')" "command -v claude"
  check "python3" "command -v python3"
  check "the Symposium skill, installed machine-wide, with RUNS.md" "[ -f $HOME/.claude/skills/symposium/reference/RUNS.md ]"
  check "symposium-curate-data NOT installed machine-wide (it would override the QA folder's fresh build)" "[ ! -e $HOME/.claude/skills/symposium-curate-data ]"
  check "$skill_home holds only a rehearsal's files (absent, or carrying .rehearsal)" "[ ! -e $skill_home ] || [ -f $skill_home/.rehearsal ]"
  check "a container runtime" "docker info || podman info"
  check "Symposium's local data server at $server" "curl -s -o /dev/null --max-time 5 $server"
  check "the server-level user $root on this machine" "$sym use | grep -q '\"handle\": \"$root\"'"
  check "$ka and $c1 valid community names for Symposium (letters, digits, underscores; at most 20)" "valid_names $ka $c1"
  check "$ka and $c1 unused on this machine" "! $sym use | grep -q '_$name/' && [ ! -e $HOME/.symposium/admin/$ka ] && [ ! -e $HOME/.symposium/admin/$c1 ]"
  check "network access to the literature indexes (api.openalex.org)" "curl -s -o /dev/null --max-time 20 https://api.openalex.org/works?per-page=1"
  # optional: a run without it shares OpenAlex's small free daily budget (the driver README, "What you need")
  if [ -s "$HOME/.config/openalex/api_key" ]; then say "  ok    an OpenAlex API key in ~/.config/openalex/api_key"
  else say "  note  no OpenAlex API key in ~/.config/openalex/api_key; optional, the driver README says how to add one"; fi
  [ $bad = 0 ] || fail "a requirement is missing (above); the driver README, \"What you need\", says how to put each in place"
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
  say "  the QA folder $qa holds a fresh build of the skill and its Python environment"
  result deploy PASS "a fresh build in $qa"
}

step_curate_ka() {
  drive_run "curate-ka-$name" "$ka" "$here/ka-p01.md" 6 "$here/hypothesis-ka.txt" "$reh/known-answer.json"
  final_check "curate-ka-$name" "$ka" "$here/hypothesis-ka.txt" "$reh/known-answer.json"
}

step_curate_1() {
  drive_run "curate-1-$name" "$c1" "$here/p01.md" 6 "$here/hypothesis.txt"
  final_check "curate-1-$name" "$c1" "$here/hypothesis.txt"
}

step_summary() { :; }

about() {  # what each step does, with its estimate
  case $1 in
    preflight) echo "check what the rehearsal needs" ;;
    deploy) echo "clean the skill's run folders; empty the QA folder $qa but for its .venv; install a fresh build there with make deploy-local" ;;
    curate_ka) echo "the known-answer control into a new community $ka, each stop answered, then every row (about \$2–4, at most 6 turns)" ;;
    curate_1) echo "the rehearsal hypothesis into a new community $c1, each stop answered, then every row (about \$7–12, at most 6 turns)" ;;
    summary) echo "the result" ;;
  esac
}

total=$(echo $STEPS | wc -w | tr -d ' ')
say "Rehearsal $name of symposium-curate-data: communities $ka and $c1, founded by the sessions on $server."
say "It runs unattended; Ctrl-C stops it. Its log and run folders are in $R."
say "Steps: $STEPS"
say "Estimate for the whole rehearsal: about \$10–16, 1–2 h."
i=0
for step in $STEPS; do
  i=$((i + 1))
  rule "$i" "$total" "$step"
  "step_$step"
done
end PASSED 0
