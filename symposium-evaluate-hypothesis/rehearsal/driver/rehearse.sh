#!/usr/bin/env bash
# The whole rehearsal of symposium-evaluate-hypothesis, unattended, from its first step to its summary.
#   rehearsal/driver/rehearse.sh                      run it
#   rehearsal/driver/rehearse.sh --library <community>/<goal>  run it on that corpus goal, without a corpus run
#   rehearsal/driver/rehearse.sh --help               this usage
# It rehearses the known-answer control: a corpus run with the curation skill, then the evaluation of
# the control hypothesis against it. --library names an existing corpus goal of the curation skill,
# and its community, that the evaluation reads instead; the corpus run is then skipped.
# Each invocation names itself r<MMDDHHMM> (UTC). It works in two reserved communities on the local
# data server, founded by this script the first time and found after: rh_hyp_corpus, where the corpus
# run opens a new goal (mmr_corpus_<name>), and rh_hyp_eval, where the evaluation opens a new goal
# (mmr_eval_<name>). It deletes every earlier rehearsal's run folders (runs/), empties the QA folder,
# and runs every step to its end, printing each prompt it sends. Each step's checks are made once, when the step ends; a check never
# stops the rehearsal. Only a hard stop does (rehearsal/watch.py): the session's memory past RAM_GB
# (default 8), the rehearsal's spend past CEILING (default $40), a write in a community other than
# the step's own, or a turn hung: IDLE_MINUTES (default 30) with no work and no background notice
# while not waiting on a background shell command. Ctrl-C stops it too.
# It ends with a summary: every check, PASS, FAIL or NOT REACHED; any hard stop; one verdict line,
# PASS or FAIL; and, on FAIL, an agent's analysis of each failure, its root cause and one focused
# fix. Exit 0 on PASS, 1 on FAIL, 130 on Ctrl-C.
#
# MODEL and QA pass through to drive.sh. SYMPOSIUM names the Symposium command; SERVER_HANDLE the
# server-level user (default qametabroot).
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
model=${MODEL:-claude-sonnet-5-5}
CEILING=${CEILING:-40}; export CEILING
export BACKGROUND_WAIT_CEILING_MS=${BACKGROUND_WAIT_CEILING_MS:-1800000}  # milliseconds; preflight allows 10 to 60 minutes
SYMPOSIUM=$sym; export SYMPOSIUM

library=
usage_error() { echo "rehearse.sh: $1; --help prints its usage" >&2; exit 2; }
case ${1:-} in
  "") ;;
  -h|--help) awk 'NR > 1 && !/^#/ { exit } NR > 1 { sub(/^# ?/, ""); print }' "$0"; exit 0 ;;
  --library) [[ ${2:-} == ?*/?* ]] || usage_error "--library takes <community>/<goal>"; library=$2; [ $# = 2 ] || usage_error "--library <community>/<goal> is its only argument" ;;
  *) usage_error "unknown argument $1" ;;
esac

name=r$(date -u +%m%d%H%M)
# reserved: founded once, then found; each run adds a goal
corpus_ka=${library%%/*}; corpus_ka=${corpus_ka:-rh_hyp_corpus}; ev_ka=rh_hyp_eval
corpus_goal=${library#*/}  # with --library, the corpus goal; otherwise read from the corpus run's publishing.json
short_corpus=mmr_corpus_$name; short_eval=mmr_eval_$name
RUNS=$here/runs/rehearsal; export RUNS
R=$RUNS
STEPS="preflight deploy corpus_ka eval_ka summary"
RUN_OF="corpus_ka:corpus-ka-$name eval_ka:eval-ka-$name"
[ -z "$library" ] || { STEPS="preflight deploy eval_ka summary"; RUN_OF="eval_ka:eval-ka-$name"; }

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
finished() { python3 -c 'import json,sys; sys.exit(0 if json.load(open(sys.argv[1])).get("finished") is True else 1)' "$RUNS/$1/rundir/run.json" 2>/dev/null; }
sync_all() {  # every member's copy of each community's record; a failure is noted, and the checks read the copy as it stands
  local c m
  for c in "$@"; do
    for m in "$records/$c"/*/; do
      [ -d "$m" ] || continue
      $sym sync --user-context "$c/$(basename "$m")" > /dev/null 2>&1 \
        || echo "the record sync of $c as $(basename "$m") failed; the checks read the copy as it stands" >> "$R/notes"
    done
  done
}

stop_sessions() {  # the sessions under test and the gates they started; a background process ignores Ctrl-C
  local f
  for f in "$RUNS"/*/session-id; do [ -f "$f" ] && pkill -f "claude -p .*$(cat "$f")" 2>/dev/null; done
  stop_gates
  return 0
}
stop_gates() { pkill -f "gate --watch.*($corpus_ka|$ev_ka)/" 2>/dev/null; return 0; }  # the reserved communities' gates

analysis() {  # an agent's reading of the failures: root cause and one focused fix each
  local out
  out=$(cd "$skill_repo" && claude -p --model "$model" --output-format json --add-dir "$R" --add-dir "$corpus_repo" \
    --setting-sources project --strict-mcp-config \
    --allowedTools Read Grep Glob --permission-mode default 2>/dev/null <<EOF
A rehearsal of the skill in this folder (SKILL.md, reference/) has ended ($1); its corpus runs
use the curation skill in $corpus_repo. Its summary is below; the run folders are in $R (each run's
turnNN.prompt.md, turnNN.reply.md, turnNN.jsonl event stream, rundir/ working files) and its checks
are explained in REHEARSAL.md.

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
VALIDITY="E13"
FINAL="E15 E10 E12"

verdict_of() {  # the check files: the verdict line, by tier
  cat "$R"/checks/*.txt 2>/dev/null | python3 "$here/verdict_tiers.py" "$VALIDITY" "$FINAL"
}

summary() {  # the checks, any hard stop, the verdict, and where anything did not pass the analysis
  local verdict f
  : > "$R/summary"
  {
    echo "REHEARSAL $name of symposium-evaluate-hypothesis"
    for f in $RUN_OF; do
      f=${f#*:}
      echo ""
      if [ -f "$R/checks/$f.txt" ]; then
        echo "$f:"; sed 's/^/  /' "$R/checks/$f.txt"
      else
        echo "$f: NOT REACHED"
      fi
    done
    verdict=$(verdict_of)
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
trap 'say ""; say "Stopped by Ctrl-C."; trap - INT TERM; stop_sessions; release_lock; summary; exit 130' INT TERM
abort() { say "  $*"; release_lock; exit 1; }  # a requirement before the rehearsal is missing

# One rehearsal of curate-data or evaluate-hypothesis at a time: both use ~/.symposium-curate-data,
# and the reserved communities. The lock is a folder holding its owner's PID; a dead owner's lock is
# taken over.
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

found() {  # community admin [member]: its sessions used where this machine holds them; founded where the server lacks it
  local c=$1 admin=$2 member=${3:-} f h listed held handles
  listed=$($sym data communities list --user-context "$root" 2>/dev/null | grep -c "\"name\": \"$c\"")
  held=$($sym use 2>/dev/null | grep -c "\"user_context\": \"$c/$admin\"")
  if [ "$listed" != 0 ] && [ "$held" != 0 ]; then say "  $c exists; its sessions on this machine are used"; return 0; fi
  [ "$listed" = 0 ] || abort "$c exists on the server but this machine holds no session for it"
  [ "$held" = 0 ] || abort "$c has sessions here but is not on the server; remove them with the Symposium skill, then rerun"
  f=$R/communities/$c.json; mkdir -p "$R/communities"
  handles=$([ -n "$member" ] && printf '"%s"' "$member")
  printf '{"community": "%s", "admin": "%s", "handles": [%s], "data-server-url": "%s"}\n' "$c" "$admin" "$handles" "$server" > "$f"
  $sym bootstrap --community-file "$f" --handle "$root" >> "$R/log" 2>&1 || abort "bootstrap of $c as $root ($R/log)"
  for h in $admin $member; do
    $sym setup --invite-file "$HOME/.symposium/admin/$c/$root/$c-$h.invite" >> "$R/log" 2>&1 || abort "joining $c as $h ($R/log)"
  done
  $sym use 2>/dev/null | grep -q "\"user_context\": \"$c/$admin\"" || abort "$c founded, but no session of $admin in it"
  say "  founded $c: $admin runs its gate${member:+, $member publishes}"
}

facts_for() {  # kind, then its communities and goals: the facts answers.md writes in, one <name>=<value> a line
  echo "server=$server"
  case $1 in
    corpus) echo "corpus=$2"; echo "short_corpus=$short_corpus" ;;
    eval) echo "eval=$2"; echo "corpus=$3"; echo "corpus_goal=$4"; echo "short_eval=$short_eval" ;;
  esac
}

context_for() {  # kind, then its communities and goals: the facts the relay needs
  case $1 in
    corpus) echo "The corpus community: $2, which already exists on the Symposium data server on this machine" \
                 "($server; its server-level user is $root, already set up here) and may hold other goals. Its" \
                 "admin handle is qa_gate, who runs the gate on this machine; its member handle is qa_member, who" \
                 "publishes. The goal short name: $short_corpus." ;;
    eval) echo "The corpus goal: $4, in the corpus community $3. The eval community: $2, which already exists" \
               "on the data server on this machine ($server; its server-level user is $root) and may hold earlier" \
               "evaluations. Its admin handle is evaladmin, who runs the gate on this machine. The goal short" \
               "name: $short_eval." ;;
  esac
}

# ---- one run: the first prompt, then each stop answered from answers.md, until the run is done ----
drive_run() {  # run kind first_prompt context community [fact lines]
  local run=$1 kind=$2 prompt=$3 context=$4 comm=$5 d=$RUNS/$1 n=1 out rc t spent f
  local facts=(); while IFS= read -r f; do [ -n "$f" ] && facts+=(--fact "$f"); done <<< "${6:-}"
  local driver_kind=eval; [ "$kind" = corpus ] && driver_kind=corpus
  while :; do
    t=$(printf %02d "$n")
    spent=$(total_cost)
    if over "$spent" "$CEILING"; then
      echo "spend: the rehearsal's spend reached \$$spent, its ceiling is \$$CEILING" > "$R/hard-stop"; end
    fi
    say "  turn $n of $run, the prompt sent:"; sed 's/^/    | /' "$prompt" | tee -a "$R/log"
    KIND=$driver_kind COMMUNITY=$comm SPENT=$spent "$here/drive.sh" "$run" "$n" "$prompt" >> "$R/log" 2>&1; rc=$?
    case $rc in
      0) ;;
      2) echo "$(cat "$d/turn$t.stop") ($run, turn $n)" > "$R/hard-stop"; say "  HARD STOP: $(cat "$R/hard-stop")"; end ;;
      *) echo "$run: drive.sh ended turn $n with exit $rc; the step ends" >> "$R/notes"; return 0 ;;
    esac
    say "  reply: $d/turn$t.reply.md; session \$$(run_cost "$run"), rehearsal \$$(total_cost)"
    if [ "$kind" != corpus ] && finished "$run"; then say "  $run is finished"; return 0; fi
    if ! out=$(python3 "$here/answer.py" --reply "$d/turn$t.reply.md" --kind "$kind" --context "$context" \
        "${facts[@]}" --out "$d/p$(printf %02d $((n + 1))).md"); then
      echo "$run: the answering relay failed after turn $n; the step ends" >> "$R/notes"; return 0
    fi
    python3 -c 'import json,sys; print(json.loads(sys.argv[1])["cost_usd"])' "$out" >> "$R/answer-costs"
    # each row the next message answers, beside that message's turn
    python3 -c 'import json,sys; [print(f"{sys.argv[2]}\t{k}") for k in json.loads(sys.argv[1])["keys"]]' "$out" $((n + 1)) >> "$d/keys"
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

checked() {  # run: a check file that is complete
  local f=$R/checks/$1.txt
  if grep -q '^Traceback' "$f" || ! grep -qE '^(PASS|FAIL|NOT REACHED)' "$f"; then
    echo "FAIL         check_run.py did not complete (above)" >> "$f"
  fi
  say "  $1: $(grep -c '^PASS' "$f") pass, $(grep -c '^FAIL' "$f") fail, $(grep -c '^NOT REACHED' "$f") not reached ($f)"
}

events() { local f; for f in "$RUNS/$1"/turn*.jsonl; do printf -- '--events %s ' "$f"; done; }

corpus_run() {  # run community first-prompt
  local run=$1 c=$2 d=$RUNS/$1
  # the first prompt names the run's short name, new each invocation, so each run opens a new goal
  mkdir -p "$d"
  { cat "$3"; printf '\nUse the short name `%s` for this run and its goal.\n' "$short_corpus"; } > "$d/p01.md"
  drive_run "$run" corpus "$d/p01.md" "$(context_for corpus "$c")" "$c" "$(facts_for corpus "$c")"
  stop_gates
  sync_all "$c"
  python3 -I "$reh/check_run.py" --corpus-run --record "$records/$c/qa_member/record" --run-dir "$d/rundir" > "$R/checks/$run.txt" 2>&1
  checked "$run"
  corpus_goal=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1])).get("published_goal_name") or "")' "$d/rundir/publishing.json" 2>/dev/null)
  [ -n "$corpus_goal" ] || echo "$run: no corpus goal in its publishing.json; the evaluation has none to read" >> "$R/notes"
}

eval_run() {  # run kind eval-community corpus-community first-prompt-template hypothesis [known-answer]
  local run=$1 kind=$2 e=$3 c=$4 hyp=$6 known=${7:-} d=$RUNS/$1
  [ -n "$corpus_goal" ] || { echo "$run: not run, for want of a corpus goal" >> "$R/notes"; return 0; }
  sed "s|<CORPUS>|$c|g; s|<CORPUS_GOAL>|$corpus_goal|g; s|<EVAL>|$e|g; s|<SHORT>|$short_eval|g" "$5" > "$R/prompt-$run.md"
  drive_run "$run" "$kind" "$R/prompt-$run.md" "$(context_for "$kind" "$e" "$c" "$corpus_goal")" "$e" \
    "$(facts_for "$kind" "$e" "$c" "$corpus_goal")"
  stop_gates
  sync_all "$e" "$c"
  # shellcheck disable=SC2046
  python3 -I "$reh/check_run.py" $(events "$run") --run-dir "$d/rundir" --record "$records/$e/lead/record" \
    --hypothesis "$hyp" --model "$model" --keys "$d/keys" \
    $( [ -f "$d/approved-turn" ] && echo --approved-turn "$(cat "$d/approved-turn")" ) \
    ${known:+--known-answer "$known"} > "$R/checks/$run.txt" 2>&1
  checked "$run"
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
  check "the Symposium skill, installed machine-wide, with GOAL_ISOLATION.md" "[ -f $HOME/.claude/skills/symposium/reference/GOAL_ISOLATION.md ]"
  check "the Symposium skill passes its own version check against 0.4.3" "$sym --help --check-min-version 0.4.3 | grep -q 'Version success'"
  check "symposium-evaluate-hypothesis NOT installed machine-wide (it would override the QA folder's fresh build)" "[ ! -e $HOME/.claude/skills/symposium-evaluate-hypothesis ]"
  check "symposium-curate-data NOT installed machine-wide (it would override the QA folder's fresh build)" "[ ! -e $HOME/.claude/skills/symposium-curate-data ]"
  for h in $homes; do
    check "$h holds only a rehearsal's files (absent, or carrying .rehearsal)" "[ ! -e $h ] || [ -f $h/.rehearsal ]"
  done
  check "a container runtime" "docker info || podman info"
  check "Symposium's local data server at $server" "curl -s -o /dev/null --max-time 5 $server"
  check "the server-level user $root on this machine" "$sym use | grep -q '\"handle\": \"$root\"'"
  check "$corpus_ka and $ev_ka valid community names for Symposium (letters, digits, underscores; at most 20)" "valid_names $corpus_ka $ev_ka"
  if [ -n "$library" ]; then
    check "the corpus goal $corpus_goal in $corpus_ka, joined here as qa_member, a goal of the curation skill whose graph holds a source" \
      "$sym sync --user-context $corpus_ka/qa_member && python3 -I $reh/check_run.py --corpus-run --record $records/$corpus_ka/qa_member/record --goal $corpus_goal"
  fi
  check "network access to the literature indexes (api.openalex.org)" "curl -s -o /dev/null --max-time 20 https://api.openalex.org/works?per-page=1"
  # optional: a run without it shares OpenAlex's small free daily budget (the driver README, "What you need")
  if [ -s "$HOME/.config/openalex/api_key" ]; then say "  ok    an OpenAlex API key in ~/.config/openalex/api_key"
  else say "  note  no OpenAlex API key in ~/.config/openalex/api_key; optional, the driver README says how to add one"; fi
  check "BACKGROUND_WAIT_CEILING_MS a whole number from 600000 to 3600000 (10 to 60 minutes)" '[[ $BACKGROUND_WAIT_CEILING_MS =~ ^[1-9][0-9]*$ ]] && (( BACKGROUND_WAIT_CEILING_MS >= 600000 && BACKGROUND_WAIT_CEILING_MS <= 3600000 ))'
  [ $bad = 0 ] || abort "a requirement is missing (above); the driver README, \"What you need\", says how to put each in place"
  take_lock
  [ -n "$library" ] || found "$corpus_ka" qa_gate qa_member
  found "$ev_ka" evaladmin
}

empty_qa() {  # the QA folder, emptied but for its Python environment: nothing an earlier run left
  case "$qa" in "$HOME"/dev/qa-?*) ;; *) abort "the QA folder $qa is not under $HOME/dev/qa-*; not emptying it" ;; esac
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
      || abort "make deploy-local of $repo into $qa failed ($R/log)"
  done
  say "  the QA folder $qa holds fresh builds of this skill and the curation skill, and its Python environment"
}

step_corpus_ka() { corpus_run "corpus-ka-$name" "$corpus_ka" "$here/corpus-ka-p01.md"; }
step_eval_ka() { eval_run "eval-ka-$name" eval "$ev_ka" "$corpus_ka" "$here/eval-ka-p01.md" "$here/hypothesis-ka.txt" "$reh/known-answer.json"; }
step_summary() { end; }

about() {  # what each step does, with its estimate
  case $1 in
    preflight) echo "check what the rehearsal needs" ;;
    deploy) echo "clean both skills' run folders; empty the QA folder $qa but for its .venv; install fresh builds of both there with make deploy-local" ;;
    corpus_ka) echo "the control's corpus, a new goal $short_corpus in $corpus_ka (about \$2–4)" ;;
    eval_ka) echo "evaluate the control hypothesis, a new goal $short_eval in $ev_ka, with the known answer (about \$3–5)" ;;
    summary) echo "every check, any hard stop, the verdict, and on FAIL the analysis" ;;
  esac
}

total=$(echo $STEPS | wc -w | tr -d ' ')
say "Rehearsal $name of symposium-evaluate-hypothesis: the corpus $([ -n "$library" ] && echo "goal $corpus_goal in $corpus_ka" || echo "goal $short_corpus in $corpus_ka"), and the evaluation $short_eval in $ev_ka, on $server."
say "It runs unattended; Ctrl-C stops it. Its log and run folders are in $R."
say "Steps: $STEPS"
say "Estimate for the whole rehearsal: about \$$([ -n "$library" ] && echo 3–5 || echo 5–9), 1–2 h; spend ceiling \$$CEILING."
i=0
for step in $STEPS; do
  i=$((i + 1))
  rule "$i" "$total" "$step"
  "step_$step"
done
