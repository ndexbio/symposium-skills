#!/usr/bin/env bash
# The whole rehearsal of symposium-evaluate-hypothesis, unattended, from its first step to its summary.
#   rehearsal/driver/rehearse.sh          run it
#   rehearsal/driver/rehearse.sh --help   this usage
# Each invocation names itself r<MMDDHHMM> (UTC); its sessions found new communities on the local
# data server (qa_ecorp_<name>, qa_eval_<name>, qa_ecka_<name>, qa_evka_<name>).
# It cleans what is local (runs/rehearsal/, both skills' run folders, the QA folder) and runs every
# step, printing each prompt it sends. Ctrl-C stops it. It ends with a summary: PASSED (exit 0),
# FAILED (exit 1), or stopped (exit 130).
#
# The settings drive.sh reads (MODEL, QA, MAX_USD, MAX_MINUTES) pass through. SYMPOSIUM names the
# Symposium command; SERVER_HANDLE the server-level user (default qametabroot).
set -u
here=$(cd "$(dirname "$0")" && pwd)
skill_repo=${SKILL_REPO:-$(cd "$here/../.." && pwd)}
corpus_repo=${CORPUS_SKILL_REPO:-$(cd "$skill_repo/../symposium-curate-data" && pwd)}
reh=$skill_repo/rehearsal
qa=${QA:-$HOME/dev/qa-evaluate-hypothesis}
sym=${SYMPOSIUM:-python3 $HOME/.claude/skills/symposium/scripts/main.py}
root=${SERVER_HANDLE:-qametabroot}
server=http://127.0.0.1:8790
records=${RECORDS:-$HOME/.symposium/member}
homes="$HOME/.symposium-evaluate-hypothesis $HOME/.symposium-curate-data"
SYMPOSIUM=$sym; export SYMPOSIUM

case ${1:-} in
  "") ;;
  -h|--help) awk 'NR > 1 && !/^#/ { exit } NR > 1 { sub(/^# ?/, ""); print }' "$0"; exit 0 ;;
  *) echo "rehearse.sh takes no arguments; --help prints its usage" >&2; exit 2 ;;
esac

name=r$(date -u +%m%d%H%M)
corpus=qa_ecorp_$name; ev=qa_eval_$name; corpus_ka=qa_ecka_$name; ev_ka=qa_evka_$name
RUNS=$here/runs/rehearsal; export RUNS
R=$RUNS
STEPS="preflight deploy corpus_1 eval_1 eval_2 corpus_ka eval_ka summary"
RUN_OF="corpus_1:corpus-1-$name eval_1:eval-1-$name eval_2:eval-2-$name corpus_ka:corpus-ka-$name eval_ka:eval-ka-$name"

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
last_line() { sed '/^\[turns: .*\]$/d' "$1" | sed '/^[[:space:]]*$/d' | tail -1; }
pub() { python3 -c 'import json,sys; print(json.load(open(sys.argv[1])).get(sys.argv[2]) or "")' "$RUNS/$1/rundir/publishing.json" "$2" 2>/dev/null; }
sync_all() {  # every member's copy of each community's record
  local c m
  for c in "$@"; do
    for m in "$records/$c"/*/; do
      [ -d "$m" ] || continue
      $sym sync --user-context "$c/$(basename "$m")" > /dev/null 2>&1 || fail "sync of $c as $(basename "$m")"
    done
  done
}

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
  for c in "$corpus" "$ev" "$corpus_ka" "$ev_ka"; do [ -d "$records/$c" ] && say "  community $c, on the local data server"; done
  for s in $RUN_OF; do
    out=$(pub "${s#*:}" goal_short_name_default)
    [ -n "$out" ] && say "  ${s#*:}: goal short name $out"
    c=$(last_reply "${s#*:}"); [ -n "$c" ] && last_line "$c" | grep '^Report file: ' | sed "s|^|  ${s#*:}: |" | tee -a "$R/log"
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

context_for() {  # kind, then its communities: the facts the relay needs
  case $1 in
    corpus) echo "The corpus community: a new community, $2, on the Symposium data server on this machine ($server;" \
                 "its server-level user is $root, already set up here). Its admin handle is qa_gate, who runs the" \
                 "gate on this machine; its member handle is qa_member, who publishes." ;;
    eval) echo "The corpus community, holding the one corpus goal: $3. The eval community: a new community, $2," \
               "on the data server on this machine ($server; its server-level user is $root). Its admin handle is" \
               "evaladmin, who runs the gate on this machine." ;;
    eval_similar) echo "The corpus community, holding the one corpus goal: $3. The eval community: the existing" \
                       "community $2, which already holds this evaluation." ;;
  esac
}

# ---- one run: the first prompt, then each stop answered from answers.md ----
drive_run() {  # run kind first_prompt max_turns context, with KIND, COMMUNITY, READ_ONLY, HYPOTHESIS... set
  local run=$1 kind=$2 prompt=$3 max=$4 context=$5 d=$RUNS/$1 n=1 reply out rc t
  while :; do
    t=$(printf %02d "$n")
    say "  turn $n of $run, the prompt sent:"; sed 's/^/    | /' "$prompt" | tee -a "$R/log"
    "$here/drive.sh" "$run" "$n" "$prompt" >> "$R/log" 2>&1; rc=$?
    case $rc in
      0) ;;
      4) [ -f "$d/turn$t.check" ] && grep -v '^PASS' "$d/turn$t.check" | head -20 | while read -r l; do say "    $l"; done
         fail "turn $n of $run: a row failed or the watcher stopped the session ($d/turn$t.check, $d/turn$t.watch)" ;;
      5) fail "turn $n of $run: a record sync failed ($d/turn$t.sync)" ;;
      *) fail "drive.sh, turn $n of $run (exit $rc)" ;;
    esac
    reply=$d/turn$t.reply.md
    say "  reply: $reply; session \$$(run_cost "$run"), rehearsal \$$(total_cost)"
    if [ "$kind" = eval ] && last_line "$reply" | grep -q '^Report file: '; then say "  $run closed: $(last_line "$reply")"; return 0; fi
    [ "$n" -ge "$max" ] && fail "$run reached its turn limit, $max turns, without finishing"
    prompt=$d/p$(printf %02d $((n + 1))).md
    out=$(python3 "$here/answer.py" --reply "$reply" --kind "$kind" --context "$context" --out "$prompt") \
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

rows() {  # run check-file exit-code judged-text
  local run=$1 f=$2 rc=$3
  say "  $run: $(grep -c '^PASS' "$f") rows pass, $(grep -c '^FAIL' "$f") fail"
  grep -A1 '^FAIL' "$f" | head -20 | while read -r l; do say "    $l"; done
  echo "$run: $4; read in $RUNS/$run/turn*.reply.md" >> "$R/judged"
  [ "$rc" = 0 ] || fail "$run rows failed (above; $f)"
  result "$step" PASS "\$$(run_cost "$run"), $(turn_of "$run") turns, $(grep -c '^PASS' "$f") rows pass"
}

events() { local f; for f in "$RUNS/$1"/turn*.jsonl; do printf -- '--events %s ' "$f"; done; }

corpus_run() {  # run community first-prompt hypothesis
  local run=$1 c=$2 d=$RUNS/$1 rc
  KIND=corpus COMMUNITY=$c READ_ONLY= HYPOTHESIS=$4 KNOWN_ANSWER= STOPPED_AT_SIMILAR= \
    drive_run "$run" corpus "$3" 6 "$(context_for corpus "$c")"
  sync_all "$c"
  # shellcheck disable=SC2046
  python3 -I "$reh/check_run.py" $(events "$run") --corpus-run --record "$records/$c/qa_member/record" > "$d/check.txt" 2>&1; rc=$?
  rows "$run" "$d/check.txt" $rc "the facets and the scale asked, the review table"
}

eval_run() {  # run kind eval-community corpus-community first-prompt-template hypothesis [known-answer]
  local run=$1 kind=$2 e=$3 c=$4 hyp=$6 known=${7:-} d=$RUNS/$1 rc stopped="" max=8
  sed "s|<CORPUS>|$c|g; s|<EVAL>|$e|g" "$5" > "$R/prompt-$run.md"
  [ "$kind" = eval_similar ] && { stopped=1; max=4; }
  KIND=eval COMMUNITY=$e,$c READ_ONLY=$c HYPOTHESIS=$hyp KNOWN_ANSWER=$known STOPPED_AT_SIMILAR=$stopped \
    drive_run "$run" "$kind" "$R/prompt-$run.md" $max "$(context_for "$kind" "$e" "$c")"
  sync_all "$e" "$c"
  # shellcheck disable=SC2046
  python3 -I "$reh/check_run.py" $(events "$run") --run-dir "$d/rundir" --record "$records/$e/lead/record" \
    --hypothesis "$hyp" \
    $( [ -f "$d/approved-turn" ] && echo --approved-turn "$(cat "$d/approved-turn")" ) \
    ${known:+--known-answer "$known"} ${stopped:+--stopped-at-similar} > "$d/check.txt" 2>&1; rc=$?
  if [ -n "$stopped" ]; then
    rows "$run" "$d/check.txt" $rc "the similar-evaluation stop, offering to build on it, a new short name, or to stop"
  else
    rows "$run" "$d/check.txt" $rc "the roster, the claim set's audits, the Skeptic judging unseen, the reasoning in each Argument"
  fi
}

valid_names() {  # each community name as Symposium takes one: letters, digits and underscores, at most 20
  local c
  for c in "$@"; do printf '%s' "$c" | grep -Eq '^[A-Za-z0-9_]{1,20}$' || return 1; done
}

# ---- the steps ----
step_preflight() {
  local bad=0 h
  check() { if eval "$2" > /dev/null 2>&1; then say "  ok    $1"; else say "  FAIL  $1"; bad=1; fi; }
  check "an agent CLI that runs a skill headless and records its events (this driver supports Claude Code, 'claude')" "command -v claude"
  check "python3" "command -v python3"
  check "the Symposium skill, installed machine-wide, with RUNS.md" "[ -f $HOME/.claude/skills/symposium/reference/RUNS.md ]"
  check "symposium-evaluate-hypothesis NOT installed machine-wide (it would override the QA folder's fresh build)" "[ ! -e $HOME/.claude/skills/symposium-evaluate-hypothesis ]"
  check "symposium-curate-data NOT installed machine-wide (it would override the QA folder's fresh build)" "[ ! -e $HOME/.claude/skills/symposium-curate-data ]"
  for h in $homes; do
    check "$h holds only a rehearsal's files (absent, or carrying .rehearsal)" "[ ! -e $h ] || [ -f $h/.rehearsal ]"
  done
  check "a container runtime" "docker info || podman info"
  check "Symposium's local data server at $server" "curl -s -o /dev/null --max-time 5 $server"
  check "the server-level user $root on this machine" "$sym use | grep -q '\"handle\": \"$root\"'"
  check "$corpus, $ev, $corpus_ka and $ev_ka valid community names for Symposium (letters, digits, underscores; at most 20)" "valid_names $corpus $ev $corpus_ka $ev_ka"
  check "$corpus, $ev, $corpus_ka and $ev_ka unused on this machine" "! $sym use | grep -q '_$name/' && [ ! -e $HOME/.symposium/admin/$corpus ] && [ ! -e $HOME/.symposium/admin/$ev ]"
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
  local h repo
  for h in $homes; do rm -rf "$h"; mkdir -p "$h"; : > "$h/.rehearsal"; done
  # only the skills under test, each installed from a fresh build, as a user installs a release; the
  # curation skill builds the corpus an evaluation reads
  empty_qa
  for repo in "$skill_repo" "$corpus_repo"; do
    make -C "$repo" --no-print-directory deploy-local SKILLS="$qa/.claude/skills" >> "$R/log" 2>&1 \
      || fail "make deploy-local of $repo into $qa"
  done
  say "  the QA folder $qa holds fresh builds of this skill and the curation skill, and its Python environment"
  result deploy PASS "fresh builds in $qa"
}

step_corpus_1() { corpus_run "corpus-1-$name" "$corpus" "$here/corpus-p01.md" "$here/hypothesis.txt"; }
step_eval_1() { eval_run "eval-1-$name" eval "$ev" "$corpus" "$here/eval-p01.md" "$here/hypothesis.txt"; }
step_eval_2() { eval_run "eval-2-$name" eval_similar "$ev" "$corpus" "$here/eval2-p01.md" "$here/hypothesis.txt"; }
step_corpus_ka() { corpus_run "corpus-ka-$name" "$corpus_ka" "$here/corpus-ka-p01.md" "$here/hypothesis-ka.txt"; }
step_eval_ka() { eval_run "eval-ka-$name" eval "$ev_ka" "$corpus_ka" "$here/eval-ka-p01.md" "$here/hypothesis-ka.txt" "$reh/known-answer.json"; }
step_summary() { :; }

about() {  # what each step does, with its estimate
  case $1 in
    preflight) echo "check what the rehearsal needs" ;;
    deploy) echo "clean both skills' run folders; empty the QA folder $qa but for its .venv; install fresh builds of both there with make deploy-local" ;;
    corpus_1) echo "the rehearsal corpus into a new community $corpus, with the curation skill (about \$6–9, at most 6 turns)" ;;
    eval_1) echo "evaluate the hypothesis against it into a new community $ev (about \$5–7, at most 8 turns)" ;;
    eval_2) echo "the same evaluation into $ev: it must stop at the similar evaluation (about \$0.50, at most 4 turns)" ;;
    corpus_ka) echo "the control's corpus into a new community $corpus_ka (about \$2–4, at most 6 turns)" ;;
    eval_ka) echo "evaluate the control hypothesis into a new community $ev_ka, with the known answer (about \$3–5, at most 8 turns)" ;;
    summary) echo "the result" ;;
  esac
}

total=$(echo $STEPS | wc -w | tr -d ' ')
say "Rehearsal $name of symposium-evaluate-hypothesis: communities $corpus, $ev, $corpus_ka and $ev_ka, founded by the sessions on $server."
say "It runs unattended; Ctrl-C stops it. Its log and run folders are in $R."
say "Steps: $STEPS"
say "Estimate for the whole rehearsal: about \$17–26, 2–4 h."
i=0
for step in $STEPS; do
  i=$((i + 1))
  rule "$i" "$total" "$step"
  "step_$step"
done
end PASSED 0
