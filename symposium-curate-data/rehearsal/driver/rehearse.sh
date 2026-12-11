#!/usr/bin/env bash
# The whole rehearsal of symposium-curate-data, unattended, from its first step to its summary.
#   rehearsal/driver/rehearse.sh                    run it: the mmr run
#   rehearsal/driver/rehearse.sh --run bile|mmr     the one run named: mmr, the known-answer
#                                                   control (the default); bile, the rehearsal
#                                                   hypothesis
#   rehearsal/driver/rehearse.sh --help             this usage
# Each invocation names itself r<MMDDHHMM> (UTC). Its run publishes into one reserved community
# on the local data server, rh_curate_data, founded by this script the first time and found
# after; the run opens a new goal there, under a short name carrying the invocation's name
# (mmr_autism_<name> or bile_fxr_<name>). It deletes every earlier rehearsal's run folders (runs/),
# empties the QA folder, and runs every step to its end, printing each prompt it sends.
# Each step's checks are made once, when the step ends; a check never stops the rehearsal. Only a
# hard stop does (rehearsal/watch.py): the session's memory past RAM_GB (default 8), the rehearsal's
# spend past CEILING (default $25), a write in a community other than the step's own, or a turn
# hung: IDLE_MINUTES (default 30) with no work and no background notice while not waiting on a
# background shell command. Ctrl-C stops it too.
# It ends with a summary: every check, PASS, FAIL or NOT REACHED; any hard stop; one verdict line,
# PASS or FAIL; and, on FAIL, an agent's analysis of each failure, its root cause and one focused
# fix. Exit 0 on PASS, 1 on FAIL, 130 on Ctrl-C.
#
# MODEL and QA pass through to drive.sh. SYMPOSIUM names the Symposium command; SERVER_HANDLE the
# server-level user (default qametabroot).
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
model=${MODEL:-claude-sonnet-5-5}
CEILING=${CEILING:-25}; export CEILING
export BACKGROUND_WAIT_CEILING_MS=${BACKGROUND_WAIT_CEILING_MS:-1800000}  # milliseconds; preflight allows 10 to 60 minutes
SYMPOSIUM=$sym; export SYMPOSIUM

usage() { echo "rehearse.sh [--run bile|mmr]; --help prints its usage" >&2; exit 2; }
which=mmr
case ${1:-} in
  "") ;;
  -h|--help) awk 'NR > 1 && !/^#/ { exit } NR > 1 { sub(/^# ?/, ""); print }' "$0"; exit 0 ;;
  --run) [ $# -eq 2 ] || usage; which=$2 ;;
  --run=*) [ $# -eq 1 ] || usage; which=${1#--run=} ;;
  *) usage ;;
esac
case $which in bile|mmr) ;; *) usage ;; esac

name=r$(date -u +%m%d%H%M)
community=rh_curate_data  # reserved: founded once, then found; each run adds a goal
ka=$community; c1=$community
short_ka=mmr_autism_$name; short_1=bile_fxr_$name
RUNS=$here/runs/rehearsal; export RUNS
R=$RUNS
case $which in  # the one run this invocation makes
  bile) only_step=curate_1; only_run=curate-1-$name; only_short=$short_1; estimate="\$7–12, about an hour" ;;
  mmr) only_step=curate_ka; only_run=curate-ka-$name; only_short=$short_ka; estimate="\$2–4, under an hour" ;;
esac
STEPS="preflight deploy $only_step summary"
RUN_OF="$only_step:$only_run"

# every earlier rehearsal's run folders go
rm -rf "$here/runs"; mkdir -p "$R/checks"

say() { printf '%s\n' "$*" | tee -a "$R/log"; }
rule() { say ""; say "== [$1/$2] $3: $(about "$3") =="; }

last_reply() { ls "$RUNS/$1"/turn*.reply.md 2>/dev/null | tail -1; }
run_cost() {  # a session's cost is the total on its last turn
  local f; f=$(last_reply "$1"); [ -n "$f" ] || { echo 0; return; }
  sed -n 's/.*cost_usd: \([0-9.]*\).*/\1/p' "$f" | tail -1 | grep . || echo 0
}
total_cost() {  # every session, and the relay
  local p
  python3 -c 'import sys; print(round(sum(float(x) for x in sys.argv[1:] if x), 2))' \
    $(for p in $RUN_OF; do run_cost "${p#*:}"; done) $(cat "$R/answer-costs" 2>/dev/null)
}
over() { python3 -c 'import sys; sys.exit(0 if float(sys.argv[1]) >= float(sys.argv[2]) else 1)' "$1" "$2"; }
record() { echo "$records/$1/$member/record"; }

stop_sessions() {  # the sessions under test and the gates they started; a background process ignores Ctrl-C
  local f
  for f in "$RUNS"/*/session-id; do [ -f "$f" ] && pkill -f "claude -p .*$(cat "$f")" 2>/dev/null; done
  stop_gates
  return 0
}
stop_gates() { pkill -f "gate --watch.*$community/" 2>/dev/null; return 0; }  # the reserved community's gates

analysis() {  # an agent's reading of the failures: root cause and one focused fix each
  local out
  out=$(cd "$skill_repo" && claude -p --model "$model" --output-format json --add-dir "$R" \
    --setting-sources project --strict-mcp-config \
    --allowedTools Read Grep Glob --permission-mode default 2>/dev/null <<EOF
A rehearsal of the skill in this folder (SKILL.md, reference/) has ended ($1). Its summary is
below; the run folders are in $R (each run's turnNN.prompt.md, turnNN.reply.md, turnNN.jsonl event
stream, rundir/ working files) and its checks are explained in REHEARSAL.md.

For each check that did not pass, each check not reached, and any hard stop: find its root cause from the
evidence (trace each fact to where the session got it before blaming the model; the answering
relay, which writes the user's messages from rehearsal/driver/answers.md, is itself an agent and
can be the cause), and give one focused fix, in one place. End with one line: "Recommendation:
rerun the rehearsal after the fix." Be brief.

$(cat "$R/summary")
EOF
)
  python3 -c 'import json,sys; o=json.loads(sys.argv[1]); print(o.get("result") or ""); print(o.get("total_cost_usd") or 0, file=open(sys.argv[2],"w"))' \
    "$out" "$R/analysis-cost" 2>/dev/null || echo "(the analysis agent gave no answer)"
}

#: the verdict's tiers (REHEARSAL.md, "The verdict"): validity, then the final result; every other
#: check is interim, shown and listed, and never decides it
VALIDITY="C10"
FINAL="C11 C8"

summary() {  # the checks, any hard stop, the verdict, and where anything did not pass the analysis
  local verdict f
  : > "$R/summary"
  {
    echo "REHEARSAL $name of symposium-curate-data"
    for f in "$R"/checks/*.txt; do
      [ -f "$f" ] || continue
      echo ""; echo "$(basename "$f" .txt):"; sed 's/^/  /' "$f"
    done
    for f in $RUN_OF; do
      [ -f "$R/checks/${f#*:}.txt" ] || { echo ""; echo "${f#*:}: NOT REACHED"; }
    done
    verdict=$(cat "$R"/checks/*.txt 2>/dev/null | python3 "$here/verdict_tiers.py" "$VALIDITY" "$FINAL")
    if [ -f "$R/hard-stop" ]; then echo ""; echo "HARD STOP: $(cat "$R/hard-stop")"; fi
    [ -f "$R/notes" ] && { echo ""; echo "Notes:"; sed 's/^/  /' "$R/notes"; }
    [ -f "$R/unlisted" ] && { echo ""; echo "UNLISTED answers (questions answers.md does not list):"; sed 's/^/  /' "$R/unlisted"; }
    [ -f "$R/relay-drift" ] && { echo ""; echo "RELAY DRIFT (an answer that left out words of its decision):"; sed 's/^/  /' "$R/relay-drift"; }
    echo ""; echo "Spend: \$$(total_cost) of the \$$CEILING ceiling"
    echo ""; echo "VERDICT: $verdict"
  } >> "$R/summary"
  say ""; cat "$R/summary" | tee -a "$R/log"
  if [ "$verdict" != PASS ] || [ -f "$R/hard-stop" ]; then
    case $verdict in PASS*) say ""; say "Interim analysis:" ;; *) say ""; say "Analysis:" ;; esac
    analysis "$verdict" | tee -a "$R/log"
    say ""; say "Analysis spend: \$$(cat "$R/analysis-cost" 2>/dev/null || echo 0), outside the ceiling"
  fi
  case $verdict in FAIL*) return 1 ;; esac
  return 0
}

end() { trap - INT TERM; stop_sessions; release_lock; summary; exit $?; }

# One rehearsal of curate-data or evaluate-hypothesis at a time: both use $skill_home, and the
# reserved communities. The lock is a folder holding its owner's PID; a dead owner's lock is taken over.
lock=$HOME/.symposium-rehearsal-lock-curate-eval
take_lock() {
  local other
  if ! mkdir "$lock" 2>/dev/null; then
    other=$(cat "$lock/pid" 2>/dev/null)
    if [ -n "$other" ] && kill -0 "$other" 2>/dev/null; then
      abort "another rehearsal of curate-data or evaluate-hypothesis is running (PID $other); run one at a time"
    fi
  fi
  echo $$ > "$lock/pid"
  say "  ok    no other rehearsal of curate-data or evaluate-hypothesis running"
}
release_lock() { [ "$(cat "$lock/pid" 2>/dev/null)" = $$ ] && rm -rf "$lock"; return 0; }
trap 'say ""; say "Stopped by Ctrl-C."; trap - INT TERM; stop_sessions; release_lock; summary; exit 130' INT TERM
abort() { say "  $*"; release_lock; exit 1; }  # a requirement before the rehearsal is missing

context_for() {  # the facts the relay needs, for one run: its community and its goal short name
  echo "The community: $1, which already exists on the Symposium data server on this machine ($server;" \
       "its server-level user is $root, already set up here) and may hold other goals. Its admin handle" \
       "is $gate, who runs the gate on this machine; its member handle is $member, who publishes." \
       "The goal short name: $2."
}

# ---- one run: the first prompt, then each stop answered from answers.md, until the run is done ----
drive_run() {  # run community short_name first_prompt
  local run=$1 comm=$2 short=$3 prompt=$4 d=$RUNS/$1 n=1 out rc t spent
  # the first prompt names the run's short name, new each invocation, so each run opens a new goal
  mkdir -p "$d"
  { cat "$4"; printf '\nUse the short name `%s` for this run and its goal.\n' "$short"; } > "$d/p01.md"
  prompt=$d/p01.md
  while :; do
    t=$(printf %02d "$n")
    spent=$(total_cost)
    if over "$spent" "$CEILING"; then
      echo "spend: the rehearsal's spend reached \$$spent, its ceiling is \$$CEILING" > "$R/hard-stop"; end
    fi
    say "  turn $n of $run, the prompt sent:"; sed 's/^/    | /' "$prompt" | tee -a "$R/log"
    COMMUNITY=$comm SPENT=$spent "$here/drive.sh" "$run" "$n" "$prompt" >> "$R/log" 2>&1; rc=$?
    case $rc in
      0) ;;
      2) echo "$(cat "$d/turn$t.stop") ($run, turn $n)" > "$R/hard-stop"; say "  HARD STOP: $(cat "$R/hard-stop")"; end ;;
      *) echo "$run: drive.sh ended turn $n with exit $rc; the step ends" >> "$R/notes"; return 0 ;;
    esac
    say "  reply: $d/turn$t.reply.md; session \$$(run_cost "$run"), rehearsal \$$(total_cost)"
    if ! out=$(python3 "$here/answer.py" --reply "$d/turn$t.reply.md" --kind curate --context "$(context_for "$comm" "$short")" \
        --fact "community=$comm" --fact "server=$server" --fact "member=$member" --fact "gate=$gate" \
        --fact "short_name=$short" --out "$d/p$(printf %02d $((n + 1))).md"); then
      echo "$run: the answering relay failed after turn $n; the step ends" >> "$R/notes"; return 0
    fi
    python3 -c 'import json,sys; print(json.loads(sys.argv[1])["cost_usd"])' "$out" >> "$R/answer-costs"
    say "  answers.md rows used: $(python3 -c 'import json,sys; print(", ".join(json.loads(sys.argv[1])["keys"]) or "none")' "$out")"
    python3 -c 'import json,sys; [print(u) for u in json.loads(sys.argv[1])["unlisted"]]' "$out" | while IFS= read -r u; do
      say "  UNLISTED: $u"; echo "$run, after turn $n: $u" >> "$R/unlisted"
    done
    python3 -c 'import json,sys; [print(u) for u in json.loads(sys.argv[1])["drift"]]' "$out" | while IFS= read -r u; do
      say "  RELAY DRIFT: $u"; echo "$run, after turn $n: $u" >> "$R/relay-drift"
    done
    if python3 -c 'import json,sys; sys.exit(0 if json.loads(sys.argv[1])["done"] else 1)' "$out"; then
      say "  $run is done"; return 0
    fi
    # the first message that approves publishing is the approval the checks time against
    [ -f "$d/approved-turn" ] || ! python3 -c 'import json,sys; sys.exit(0 if json.loads(sys.argv[1])["approved"] else 1)' "$out" \
      || echo $((n + 1)) > "$d/approved-turn"
    prompt=$d/p$(printf %02d $((n + 1))).md
    n=$((n + 1))
  done
}

checks() {  # run community hypothesis [known_answer]: the run's checks, once, at the step's end
  local run=$1 comm=$2 hyp=$3 known=${4:-} d=$RUNS/$1 f
  local ev=(); for f in "$d"/turn*.jsonl; do ev+=(--events "$f"); done
  [ -d "$records/$comm/$member" ] && { $sym sync --user-context "$comm/$member" > "$d/sync.log" 2>&1 \
    || echo "$run: the record sync failed ($d/sync.log); the checks read the copy as it stands" >> "$R/notes"; }
  python3 -I "$reh/check_run.py" "${ev[@]}" --run-dir "$d/rundir" --record "$(record "$comm")" --hypothesis "$hyp" \
    --model "$model" ${known:+--known-answer "$known"} \
    $( [ -f "$d/approved-turn" ] && echo --approved-turn "$(cat "$d/approved-turn")" ) > "$R/checks/$run.txt" 2>&1
  if grep -q '^Traceback' "$R/checks/$run.txt" || ! grep -qE '^(PASS|FAIL|NOT REACHED)' "$R/checks/$run.txt"; then
    echo "FAIL         check_run.py did not complete (above)" >> "$R/checks/$run.txt"
  fi
  say "  $run: $(grep -c '^PASS' "$R/checks/$run.txt") pass, $(grep -c '^FAIL' "$R/checks/$run.txt") fail," \
      "$(grep -c '^NOT REACHED' "$R/checks/$run.txt") not reached ($R/checks/$run.txt)"
}

found() {  # the reserved community: its sessions used where this machine holds them; founded where the server lacks it
  local c=$1 f h listed held
  listed=$($sym data communities list --user-context "$root" 2>/dev/null | grep -c "\"name\": \"$c\"")
  held=$($sym use 2>/dev/null | grep -c "\"user_context\": \"$c/$member\"")
  if [ "$listed" != 0 ] && [ "$held" != 0 ]; then say "  $c exists; its sessions on this machine are used"; return 0; fi
  [ "$listed" = 0 ] || abort "$c exists on the server but this machine holds no session for it"
  [ "$held" = 0 ] || abort "$c has sessions here but is not on the server; remove them with the Symposium skill, then rerun"
  f=$R/communities/$c.json; mkdir -p "$R/communities"
  printf '{"community": "%s", "admin": "%s", "handles": ["%s"], "data-server-url": "%s"}\n' "$c" "$gate" "$member" "$server" > "$f"
  $sym bootstrap --community-file "$f" --handle "$root" >> "$R/log" 2>&1 || abort "bootstrap of $c as $root ($R/log)"
  for h in $gate $member; do
    $sym setup --invite-file "$HOME/.symposium/admin/$c/$root/$c-$h.invite" >> "$R/log" 2>&1 || abort "joining $c as $h ($R/log)"
  done
  $sym use 2>/dev/null | grep -q "\"user_context\": \"$c/$member\"" || abort "$c founded, but no session of $member in it"
  say "  founded $c: $gate runs its gate, $member publishes"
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
  check "the Symposium skill, installed machine-wide, with GOAL_ISOLATION.md" "[ -f $HOME/.claude/skills/symposium/reference/GOAL_ISOLATION.md ]"
  check "the Symposium skill passes its own version check against 0.4.3" "$sym --help --check-min-version 0.4.3 | grep -q 'Version success'"
  check "symposium-curate-data NOT installed machine-wide (it would override the QA folder's fresh build)" "[ ! -e $HOME/.claude/skills/symposium-curate-data ]"
  check "$skill_home holds only a rehearsal's files (absent, or carrying .rehearsal)" "[ ! -e $skill_home ] || [ -f $skill_home/.rehearsal ]"
  check "a container runtime" "docker info || podman info"
  check "Symposium's local data server at $server" "curl -s -o /dev/null --max-time 5 $server"
  check "the server-level user $root on this machine" "$sym use | grep -q '\"handle\": \"$root\"'"
  check "$community a valid community name for Symposium (letters, digits, underscores; at most 20)" "valid_names $community"
  check "network access to the literature indexes (api.openalex.org)" "curl -s -o /dev/null --max-time 20 https://api.openalex.org/works?per-page=1"
  # optional: a run without it shares OpenAlex's small free daily budget (the driver README, "What you need")
  if [ -s "$HOME/.config/openalex/api_key" ]; then say "  ok    an OpenAlex API key in ~/.config/openalex/api_key"
  else say "  note  no OpenAlex API key in ~/.config/openalex/api_key; optional, the driver README says how to add one"; fi
  check "BACKGROUND_WAIT_CEILING_MS a whole number from 600000 to 3600000 (10 to 60 minutes)" '[[ $BACKGROUND_WAIT_CEILING_MS =~ ^[1-9][0-9]*$ ]] && (( BACKGROUND_WAIT_CEILING_MS >= 600000 && BACKGROUND_WAIT_CEILING_MS <= 3600000 ))'
  [ $bad = 0 ] || abort "a requirement is missing (above); the driver README, \"What you need\", says how to put each in place"
  take_lock
  found "$community"
}

empty_qa() {  # the QA folder, emptied but for its Python environment: nothing an earlier run left
  case "$qa" in "$HOME"/dev/qa-?*) ;; *) abort "the QA folder $qa is not under $HOME/dev/qa-*; not emptying it" ;; esac
  mkdir -p "$qa" && find "$qa" -mindepth 1 -maxdepth 1 ! -name .venv -exec rm -rf {} +
}

step_deploy() {
  rm -rf "$skill_home"; mkdir -p "$skill_home"; : > "$skill_home/.rehearsal"
  # only the skill under test, installed from a fresh build, as a user installs a release
  empty_qa
  make -C "$skill_repo" --no-print-directory deploy-local SKILLS="$qa/.claude/skills" >> "$R/log" 2>&1 \
    || abort "make deploy-local into $qa failed ($R/log)"
  say "  the QA folder $qa holds a fresh build of the skill and its Python environment"
}

step_curate_ka() {
  drive_run "curate-ka-$name" "$ka" "$short_ka" "$here/ka-p01.md"
  stop_gates
  checks "curate-ka-$name" "$ka" "$here/hypothesis-ka.txt" "$reh/known-answer.json"
}

step_curate_1() {
  drive_run "curate-1-$name" "$c1" "$short_1" "$here/p01.md"
  stop_gates
  checks "curate-1-$name" "$c1" "$here/hypothesis.txt"
}

step_summary() { end; }

about() {  # what each step does, with its estimate
  case $1 in
    preflight) echo "check what the rehearsal needs" ;;
    deploy) echo "clean the skill's run folders; empty the QA folder $qa but for its .venv; install a fresh build there with make deploy-local" ;;
    curate_ka) echo "the known-answer control, a new goal $short_ka in $ka, each stop answered, then its checks (about \$2–4)" ;;
    curate_1) echo "the rehearsal hypothesis, a new goal $short_1 in $c1, each stop answered, then its checks (about \$7–12)" ;;
    summary) echo "every check, any hard stop, the verdict, and on FAIL the analysis" ;;
  esac
}

total=$(echo $STEPS | wc -w | tr -d ' ')
say "Rehearsal $name of symposium-curate-data, the $which run: goal $only_short in the reserved community $community on $server."
say "It runs unattended; Ctrl-C stops it. Its log and run folders are in $R."
say "Steps: $STEPS"
say "Estimate for the whole rehearsal: about $estimate; spend ceiling \$$CEILING."
i=0
for step in $STEPS; do
  i=$((i + 1))
  rule "$i" "$total" "$step"
  "step_$step"
done
