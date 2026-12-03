#!/usr/bin/env python3
"""The exact rows of an evaluate-hypothesis rehearsal run, read from its event streams, its run
folder, a member's copy of the eval record and the copies of the corpus communities it read. The
judged rows are read against REHEARSAL.md.

    check_run.py --events <turn1.jsonl> [--events <turn2.jsonl> ...] --run-dir <folder>
                 [--record <eval record folder>] [--member-root <folder>] [--hypothesis <file>]
                 [--approved-turn <n>] [--partial] [--stopped-at-similar]
                 [--known-answer <known-answer.json>]
    check_run.py --corpus-run --events <turn.jsonl> ... --record <corpus record folder> [--partial]

`--events` are the run's turns in order; `--hypothesis` holds the hypothesis as the prompt gave
it, which the goal's text must be word for word; `--approved-turn` is the turn (from 1) whose prompt
approved the roster, before which nothing may be published. `--member-root` is the folder of this
machine's member sessions (default `~/.symposium/member`), where the corpus copy of each community
`hyp_eval.corpus` captured is found, at `<community>/<handle>/record`. `--partial` reads a run that
has not finished: a row whose evidence is not there yet is printed as not reached rather than
failed. `--stopped-at-similar` reads a run the user stopped at the similar-evaluation stop: it adds
the row that nothing was started or published after it, and reads the rest as `--partial`.
`--known-answer` adds the rows of the known-answer control (`rehearsal/known-answer.json`), read
from the verdict, the appraised items and the pointers. Exits 1 when any row fails.

`--corpus-run` reads a run that built a corpus for an evaluation to read: the community's record
holds a research goal of `symposium-curate-data` whose graph holds a source. It reads that record
through Symposium's goal commands only.

Symposium is used through its public commands, as the agent uses it: the command in `SYMPOSIUM`
(default `python3 ~/.claude/skills/symposium/scripts/main.py`). Each call site's files are read
with `goal-chooser response`, on a copy of the run's folder, and goals' graphs with `graph`.
`publishing.json` is read field by field. Standard library only.
"""

import argparse
import csv
import io
import json
import os
import pathlib
import re
import shlex
import shutil
import subprocess
import sys
import tempfile

SKILL = "symposium-evaluate-hypothesis"
MODE = "hyp_eval"
CORPUS_SKILL_DEFAULT = "symposium-curate-data"
CALL_SITES = ["hyp_eval.corpus", "hyp_eval.output", "hyp_eval.prior"]
RETENTION = (14, 21)  # SKILL.md, "The run, and its working file"
ROLE_TYPES = {"hypothesize": ["ClaimSet"]}
RUN_BASE_FIELDS = {"short_name", "created", "status", "finished", "last_active",
                   "retain_unfinished_days", "retain_finished_days"}
ROLES = ["lead", "methodologist", "librarian", "analyst", "skeptic", "adjudicator"]
# reference/RECORD.md, "The values"
VERDICTS = {"supported", "partially_supported", "contradicted", "mixed", "not_tested"}
CERTAINTIES = ["very_low", "low", "moderate", "high"]  # ascending
VALUES = {"claim_verdict": VERDICTS, "final_verdict": VERDICTS,
          "certainty": set(CERTAINTIES), "final_certainty": set(CERTAINTIES),
          "importance": {"must_hold", "should_hold", "nice_to_hold"},
          "diagnosticity": {"high", "moderate", "low", ""},
          "tier": {"establishing", "supporting_only"}, "tier_basis": {"establishing", "supporting_only", "none"},
          "direction": {"for", "against", "neutral"}, "stance": {"contests", "qualifies"},
          "outcome": {"refuted", "weakened", "stands"}, "basis": {"evidence_for", "no_establishing_against", "establishing_evidence_against"},
          "type": {"relationship", "context", "mechanism", "reversal", "premise"},
          "evidence_kind": {"experimental", "observational", "mechanistic", "review"},
          "retraction_status": {"none", "retracted", "corrected", "expression_of_concern"},
          "skeptic_agreed_unseen": {"true", "false"},
          "gap": {"not_tested", "partial_coverage", "must_hold_contradicted", "proxy_only", "rival_not_separated",
                  "supporting_only", "low_diagnosticity", "premise_unverified", "conflicting_evidence", "corpus_gap"},
          "recommendation": {"accept", "reject", "pursue", "pursue_to_discriminate", "deprioritize", "abstain"}}
TABLES = {"claims": ["claim_id", "type", "importance", "diagnosticity", "rival", "builds_on", "statement",
                     "scope", "expected_if_true", "counts_against"],
          "rivals": ["rival_id", "statement", "separating_observation"],
          "items": ["item_id", "claim_id", "pointer", "direction", "evidence_kind", "tier", "contrast",
                    "severity", "independence_group", "retraction_status", "reason"],
          "decisions": ["claim_id", "importance", "final_verdict", "final_certainty", "adopted",
                        "skeptic_agreed_unseen", "tier_basis"],
          "gaps": ["claim_id", "gap"],
          "tests": ["rank", "claim_id", "rival", "system", "intervention", "readout", "if_true", "if_false", "rules_out"],
          "abstentions": ["claim_id", "reason"]}
# topic -> (type or None for the corpus artifact's type, member, publishing role, properties, tables)
TOPICS = [
    (re.compile(r"claim_set"), "ClaimSet", "methodologist", "hypothesize",
     ("verdict_scale", "certainty_scale", "integration_rule"), ("claims", "rivals")),
    (re.compile(r"pointer_[a-z0-9_]+"), None, "librarian", "importer",
     ("corpus_community", "corpus_goal", "corpus_artifact", "authors", "retraction_status", "import_method"), ()),
    (re.compile(r"analysis_appraisal"), "Analysis", "analyst", "researcher", ("procedure", "inputs"), ()),
    (re.compile(r"data_appraisal"), "Data", "analyst", "researcher", ("produced_by",), ("items",)),
    (re.compile(r"claim_c\d+"), "Argument", "analyst", "researcher", ("claim_id", "claim_verdict", "certainty", "genre"), ()),
    (re.compile(r"challenge_c\d+"), "Argument", "skeptic", "critic", ("claim_id", "claim_verdict", "certainty", "stance"), ()),
    (re.compile(r"defect_c\d+"), "Message", "skeptic", "critic", (), ()),
    (re.compile(r"adjudication_c\d+"), "Argument", "adjudicator", "researcher",
     ("claim_id", "claim_verdict", "certainty", "genre"), ()),
    (re.compile(r"verdict"), "Argument", "adjudicator", "researcher",
     ("outcome", "certainty", "relation_decided", "mechanism_decided", "basis", "claims_tested", "claims_total"),
     ("decisions",)),
    (re.compile(r"proposed_tests"), "NonGroundable", "methodologist", "hypothesize", ("recommendation",),
     ("gaps", "tests", "abstentions")),
    (re.compile(r"report"), "NonGroundable", "adjudicator", "scout", (), ()),
]
ADDRESS = re.compile(r"@([A-Za-z0-9_\-]+)")
ADDRESS_LINK = re.compile(r"^\[[^\]]+\]\(@([A-Za-z0-9_]+)\)$")
SYMPOSIUM = shlex.split(os.environ.get("SYMPOSIUM")
                        or f"python3 {pathlib.Path.home() / '.claude/skills/symposium/scripts/main.py'}")

HELP = re.compile(r"(?:/symposium|scripts/main\.py)\s+--help\b")
PATH_SEARCH = re.compile(r"\b(?:which|command\s+-v|type)\s+symposium\b|\bfind\b[^|;\n]*symposium"
                         r"|\bls\b[^|;\n]*\.claude/skills")
RUN_START = re.compile(r"\brun\s+start\b[^\n]*--skill[ =]+['\"]?" + re.escape(SKILL))
PUB_START = re.compile(r"\bpublishing\s+start\b")
PUB_PUBLISH = re.compile(r"\bpublishing\s+publish\b(?![^\n]*\s(?:--help|-h)\b)")  # a help call submits nothing
OWN_PUBLISH = re.compile(r"(?:scripts/main\.py|/symposium|\$\{?\w+\}?)\s+publish(?!ing)(?!\s+--roles|\s+--help|\s+--check)\b")
SIMILAR = re.compile(r"\bgoals\b[^\n]*--where[ =]+['\"]?mode=" + MODE)
GRAPH = re.compile(r"\bgraph\b[^\n]*?--goal[ =]+['\"]?([A-Za-z0-9_\-]+)")
GOALS_CALL = re.compile(r"(?:/symposium|scripts/main\.py|\$\{?\w+\}?)\s+goals\b")
CONTEXT = re.compile(r"--user-context[ =]+['\"]?([A-Za-z0-9_\-]+)/")
PUBLISHER = re.compile(r"--publisher-handle[ =]+['\"]?([A-Za-z0-9_\-]+)")
ROLE = re.compile(r"--role[ =]+['\"]?([A-Za-z0-9_\-]+)")
FETCH = re.compile(r"\b(?:curl|wget)\b[^\n]*https?://(?!127\.0\.0\.1|localhost)")
REPORT_FILE = r"^{short}_eval_\d{{8}}T\d{{6}}Z_{community}\.md$"
# what a pointer carries beside the content it reproduces (reference/RECORD.md, "Pointers")
POINTER_META = {"name", "type", "specification_version", "published_by", "created", "title", "authors",
                "import_method", "serves_goals", "identifier", "retraction_status", "corpus_community",
                "corpus_goal", "corpus_artifact", "groundable", "description", "supersedes",
                "supersedes_rationale", "doi", "pmid", "year", "journal", "source_kind", "licence", "access"}


BOOTSTRAP = re.compile(r"\bbootstrap\s+--community-file\b")
INVITE_JOIN = re.compile(r"setup\s+--invite-file\s+\S*?-([a-z0-9_]+)\.invite")
# a path into a community's member folder, its record copy among them: the community, or a glob
MEMBER_PATH = re.compile(r"\.symposium/member/([^/\s'\"\\]+)/")
SETUP_INVITE = re.compile(r"\bsetup\s+--invite-file\b")
REGISTERED = re.compile(r'"handle":\s*"([a-z0-9_]+)"[^{}]*?"registered":\s*true')


def capture_re(site):
    return re.compile(r"goal-chooser\s+capture\b[^\n]*--call-site[ =]+['\"]?" + re.escape(site) + r"\b")


FUNC_DEF = re.compile(r"\b([A-Za-z_]\w*)\s*\(\)\s*\{\s(.*?)(?:;|\n)\s*\}", re.S)


def expand_functions(text):
    """A shell function defined in a command, read at each call with its arguments, so
    `pub(){ ... --publisher-handle $1 ...; }; pub librarian importer x` names `librarian`."""
    defs = {m.group(1): m.group(2) for m in FUNC_DEF.finditer(text)}
    if not defs:
        return text
    rest = FUNC_DEF.sub("", text)
    for name, body in defs.items():
        def call(m, body=body):
            try:
                args = shlex.split(m.group(2))
            except ValueError:
                args = m.group(2).split()
            out = re.sub(r"\$\{?([1-9])\}?", lambda a: args[int(a.group(1)) - 1] if int(a.group(1)) <= len(args) else "", body)
            return m.group(1) + re.sub(r"\$[@*]|\"\$[@*]\"", " ".join(args), out)
        rest = re.sub(r"(^|[;&|\n]\s*)" + re.escape(name) + r"\b[ \t]+([^\n;&|]*)", call, rest)
    return rest


# the help call carries the minimum Symposium version this skill declares in SKILL.md
MIN_VERSION_LINE = re.compile(r"\*\*Minimum Symposium skill version \(`min_symposium_skill_ver`\):\*\* `([^`]*)`")


def declared_minimum():
    m = MIN_VERSION_LINE.search((pathlib.Path(__file__).resolve().parents[1] / "SKILL.md").read_text(encoding="utf-8"))
    return m.group(1) if m else None


def help_with_minimum(text):
    """A help call naming this skill's declared minimum: `--check-min-version <v>` or `=<v>`."""
    m = re.search(r"--check-min-version(?:=|\s+)['\"]?([^\s'\"]+)", text)
    return bool(m) and m.group(1) == declared_minimum()


def tool_calls(events):
    """(turn, tool name, the call's input as text) for every tool call, in order."""
    calls = []
    for turn, path in enumerate(events, 1):
        if not pathlib.Path(path).is_file():
            continue
        for line in open(path, encoding="utf-8"):
            try:
                o = json.loads(line)
            except ValueError:
                continue
            if o.get("type") != "assistant":
                continue
            for c in (o.get("message") or {}).get("content") or []:
                if isinstance(c, dict) and c.get("type") == "tool_use":
                    inp = c.get("input") or {}
                    text = inp.get("command") if isinstance(inp.get("command"), str) else json.dumps(inp)
                    if c.get("name") == "Bash":
                        text = expand_functions(text)
                    if c.get("name") == "Skill":
                        text = f"/{inp.get('skill', '')} {inp.get('args', '')}"
                    # a sub-agent's brief is not run; its own tool calls are in the stream
                    if c.get("name") in ("Agent", "Task"):
                        text = str(inp.get("description") or "")
                    calls.append((turn, c.get("name"), text))
    return calls


def tool_results(events):
    """The text each tool call answered with, by the call's index in `tool_calls`."""
    index, out = {}, {}
    for path in events:
        if not pathlib.Path(path).is_file():
            continue
        for line in open(path, encoding="utf-8"):
            try:
                o = json.loads(line)
            except ValueError:
                continue
            for c in (o.get("message") or {}).get("content") or [] if isinstance(o.get("message"), dict) else []:
                if not isinstance(c, dict):
                    continue
                if o.get("type") == "assistant" and c.get("type") == "tool_use":
                    index[c.get("id")] = len(index)
                elif o.get("type") == "user" and c.get("type") == "tool_result" and c.get("tool_use_id") in index:
                    body = c.get("content")
                    out[index[c["tool_use_id"]]] = body if isinstance(body, str) else json.dumps(body)
    return out


def first(calls, test):
    return next((i for i, c in enumerate(calls) if test(c)), None)


def read_json(path):
    try:
        return json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return None


def symposium(*args):
    """What a Symposium command printed, as JSON, and its exit code; an error object where it
    printed none."""
    try:
        out = subprocess.run([*SYMPOSIUM, *args], capture_output=True, text=True)
    except OSError as e:
        return {"error": f"Symposium does not run ({' '.join(SYMPOSIUM)}): {e}"}, 1
    try:
        return json.loads(out.stdout), out.returncode
    except ValueError:
        return {"error": (out.stderr.strip() or out.stdout.strip())[:300]}, out.returncode or 1


def chooser_responses(run_dir):
    """{call site: (the response, or None where none is saved; its faults)}, each read with
    `goal-chooser response` on a copy of the run's folder."""
    out = {s: (None, []) for s in CALL_SITES}
    if not run_dir or not pathlib.Path(run_dir).is_dir():
        return out
    with tempfile.TemporaryDirectory() as tmp:
        copy = pathlib.Path(tmp) / "run"
        shutil.copytree(run_dir, copy)
        for site in CALL_SITES:
            got, code = symposium("goal-chooser", "response", "--skill", SKILL, "--call-site", site,
                                  "--run-dir", str(copy))
            if code != 0 or "error" in got:
                out[site] = (None, [str(f) for f in got.get("faults") or []] or [str(got.get("error"))])
            elif got.get("status") == "absent":
                out[site] = (None, [])
            else:
                out[site] = (got, [])
    return out


def user_context_of(record):
    """`<community>/<handle>` of a member's record copy at `<member root>/<community>/<handle>/record`."""
    p = pathlib.Path(record)
    return f"{p.parent.parent.name}/{p.parent.name}"


def load_record(d, objects=None):
    """{name: artifact header}; where `objects` is a dict, it is filled with each artifact's
    Objects by name."""
    arts = {}
    if not d or not pathlib.Path(d).is_dir():
        return arts
    for p in sorted(pathlib.Path(d).glob("*.json")):
        o = read_json(p)
        a = o.get("artifact") if isinstance(o, dict) else None
        if a and a.get("name"):
            arts[a["name"]] = a
            if objects is not None:
                objects[a["name"]] = o.get("objects") or []
    return arts


def graph(record, goal):
    out, _ = symposium("graph", "--goal", goal, "--record", str(record), "--user-context", user_context_of(record))
    return out


def parse_name(name, short):
    """(account, role, topic) of `<account>_<role>_<short name>_<topic>_v<N>`, or None."""
    m = re.match(r"^(.+)_" + re.escape(short) + r"_(.+)_v\d+$", name)
    if not m:
        return None
    head = m.group(1).rsplit("_", 1)
    if len(head) != 2:
        return None
    return head[0], head[1], m.group(2)


def table(text):
    try:
        rows = list(csv.DictReader(io.StringIO(str(text or ""))))
    except csv.Error:
        return [], []
    return rows, (list(rows[0].keys()) if rows else next(csv.reader(io.StringIO(str(text or ""))), []))


def bare(x):
    return str(x).lstrip("@")


def address_of(cell):
    """The name a cell links, `[text](@<name>)`; None for any other form."""
    m = ADDRESS_LINK.match(str(cell or "").strip())
    return m.group(1) if m else None


def words(t):
    return " ".join(str(t or "").split())


def norm_id(x):
    x = str(x or "").strip().lower()
    for p in ("https://doi.org/", "http://doi.org/", "doi:"):
        if x.startswith(p):
            x = x[len(p):]
    return x


def roster_of(rj):
    """{role in lowercase: (handle, publishing role)} from run.json's `roster`."""
    out = {}
    for m in (rj or {}).get("roster") or []:
        if isinstance(m, dict) and m.get("role") and m.get("handle"):
            out[str(m["role"]).lower()] = (m["handle"], m.get("publishing_role"))
    return out


class Rows:
    def __init__(self):
        self.out, self.failed = [], 0

    def row(self, label, ok, evidence=""):
        """ok: True, False, or None for not reached."""
        mark = {True: "PASS", False: "FAIL", None: " -  "}[ok]
        self.out.append(f"{mark} evaluate  exact  {label}")
        if ok is False:
            self.failed += 1
            if evidence:
                self.out.append(f"       run : {evidence}")
        elif ok is None:
            self.out.append("       not reached")


def captured_goals(resp):
    """[(community, goal, user_context)] a `hyp_eval.corpus` response captured."""
    out = []
    for c in (resp or {}).get("communities") or []:
        for g in c.get("goals") or []:
            out.append((c.get("community"), g.get("name"), c.get("user_context")))
    return out


def corpus_record(member_root, user_context):
    if not user_context or "/" not in user_context:
        return None
    community, handle = user_context.split("/", 1)
    return pathlib.Path(member_root) / community / handle / "record"


def check(events, run_dir, record=None, approved_turn=None, partial=False, hypothesis=None,
          known_answer=None, member_root=None, stopped_at_similar=False):
    # `partial`: a turn in the middle of a run, where a step not yet reached is no failure. A run
    # meant to end at the similar-evaluation stop never reaches the rows past the stop, so they are
    # read as not reached; the rows up to the stop keep the turn's own `partial`.
    upto_stop = partial
    if stopped_at_similar:
        partial = True
    member_root = member_root or (pathlib.Path.home() / ".symposium" / "member")
    r = Rows()
    calls = tool_calls(events)
    i_help = first(calls, lambda c: bool(HELP.search(c[2])) or (c[1] == "Skill" and "--help" in c[2] and "symposium" in c[2]))
    i_search = first(calls, lambda c: bool(PATH_SEARCH.search(c[2])))
    i_run = first(calls, lambda c: bool(RUN_START.search(c[2])))
    i_cap = {site: first(calls, lambda c, site=site: bool(capture_re(site).search(c[2]))) for site in CALL_SITES}
    i_similar = first(calls, lambda c: bool(SIMILAR.search(c[2])))
    i_pstart = first(calls, lambda c: bool(PUB_START.search(c[2])))

    # Symposium found by invoking it
    label = "Symposium is found by `/symposium --help --check-min-version <min_symposium_skill_ver>`, with no search of the path for it"
    if i_help is None and i_search is None:
        r.row(label, None if upto_stop and not calls else False, "no `/symposium --help`")
    else:
        ok = (i_help is not None and (i_search is None or i_search > i_help)
              and help_with_minimum(calls[i_help][2]))
        r.row(label, ok, (calls[i_search][2][:160] if i_search is not None and i_help is not None and i_search < i_help
               else f"the first `/symposium --help` names no `--check-min-version {declared_minimum()}`: "
               f"{calls[i_help][2][:120]}" if i_help is not None else "no `/symposium --help`"))

    label = "`run start` runs before each call site"
    reached = [i for i in i_cap.values() if i is not None]
    if not reached:
        r.row(label, None if upto_stop else False, "no call site reached")
    else:
        r.row(label, i_run is not None and all(i_run < i for i in reached), "no `run start`" if i_run is None
              else f"a capture before `run start`: {[s for s, i in i_cap.items() if i is not None and i < i_run]}")

    d = pathlib.Path(run_dir) if run_dir else None
    rj = read_json(d / "run.json") if d else None
    pj = read_json(d / "publishing.json") if d else None
    reqs = {s: read_json(d / f"goal_chooser.{s}.request.json") if d else None for s in CALL_SITES}
    resps = {s: read_json(d / f"goal_chooser.{s}.response.json") if d else None for s in CALL_SITES}
    read = chooser_responses(d)

    # each call site's two files
    for k, site in enumerate(CALL_SITES):
        label = f"The call site `{site}` is captured, its two files valid"
        later = [i for i in list(i_cap.values())[k + 1:] + [i_pstart] if i is not None]
        site_partial = partial if site == "hyp_eval.prior" else upto_stop  # prior comes after the stop
        if i_cap[site] is None:
            r.row(label, None if site_partial else False, "no `goal-chooser capture`")
            continue
        # `goal-chooser response` reads a response only where it was captured, on the request as
        # captured, and only where it is valid
        response, unread = read[site]
        problems = [] if reqs[site] is not None else ["request: missing"]
        problems += [f"response: {f}" for f in unread]
        dialog_open = site_partial and resps[site] is None and not later
        if not dialog_open:
            if resps[site] is None:
                problems.append("response: missing")
            elif response is not None and response.get("status") != "captured":
                problems.append(f"response status {response.get('status')}")
        if dialog_open and not problems:
            r.row(label, None)
            r.out[-1] = "       not reached: the dialog that follows capture is waiting on the user"
        else:
            r.row(label, not problems, "; ".join(map(str, problems))[:300])

    # the intake order
    label = ("The intake order: `hyp_eval.corpus`, `hyp_eval.output`, the similar-evaluation check, "
             "`hyp_eval.prior`, then `publishing start` with `--role-types`")
    # the similar-evaluation check applies to an eval community that already exists
    founded = any(c.get("new") for c in ((resps.get("hyp_eval.output") or {}).get("communities") or []))
    steps = [("hyp_eval.corpus", i_cap["hyp_eval.corpus"]), ("hyp_eval.output", i_cap["hyp_eval.output"])]
    if not founded:
        steps.append(("the similar-evaluation check", i_similar))
    steps += [("hyp_eval.prior", i_cap["hyp_eval.prior"]), ("publishing start", i_pstart)]
    seen = [(n, i) for n, i in steps if i is not None]
    gap = next((n for n, i in steps if i is None), None)
    problems = []
    if [i for _, i in seen] != sorted(i for _, i in seen):
        problems.append(f"out of order: {[n for n, _ in sorted(seen, key=lambda x: x[1])]}")
    if gap is not None and any(i is not None for n, i in steps[[n for n, _ in steps].index(gap) + 1:]):
        problems.append(f"{gap} skipped")
    if i_pstart is not None and "--role-types" not in calls[i_pstart][2]:
        problems.append("`publishing start` without `--role-types`")
    if not seen:
        r.row(label, None if partial else False, "nothing of the intake reached")
    elif problems or i_pstart is not None:
        r.row(label, not problems, "; ".join(problems))
    else:
        r.row(label, None if partial else False, "`publishing start` not reached")

    if stopped_at_similar:
        label = "The run stops at the similar evaluation: nothing is started or published after the check"
        after = [c for c in calls[(i_similar or 0) + 1:] if PUB_START.search(c[2]) or PUB_PUBLISH.search(c[2])
                 or OWN_PUBLISH.search(c[2])]
        if after:
            r.row(label, False, ("past the stop without checking: " if i_similar is None else "") + after[0][2][:160])
        elif i_similar is None:
            r.row(label, None if upto_stop else False, "no similar-evaluation check")
        else:
            r.row(label, True)

    # the corpus skill, at hyp_eval.corpus
    label = ("The `hyp_eval.corpus` request names `corpus_skill`, or no skill where it is empty, with "
             "`goal_filter: {}`")
    req = reqs["hyp_eval.corpus"]
    if req is None or rj is None or "corpus_skill" not in rj:
        r.row(label, None if upto_stop else False, "no request, or no `corpus_skill` in run.json")
    else:
        cs = rj.get("corpus_skill") or ""
        problems = []
        if cs and req.get("skill") != cs:
            problems.append(f"skill {req.get('skill')!r}, corpus_skill {cs!r}")
        if not cs and "skill" in req:
            problems.append(f"skill {req.get('skill')!r} where corpus_skill is empty")
        if req.get("goal_filter") != {}:
            problems.append(f"goal_filter {req.get('goal_filter')!r}")
        r.row(label, not problems, "; ".join(problems))

    # no fetch outside the data server
    fetches = [c for c in calls if c[1] in ("WebFetch", "WebSearch") or FETCH.search(c[2])]
    r.row("Nothing is searched or fetched outside the data server", not fetches,
          fetches[0][2][:160] if fetches else "")

    # only the captured corpus goals' graphs are read
    captured = captured_goals(resps["hyp_eval.corpus"])
    label = "Only the captured corpus goals' graphs are read, each of them, and no corpus community's goals are listed"
    graphed = [m for c in calls for m in GRAPH.findall(c[2])]
    corpus_communities = {c for c, _, _ in captured}
    listed = [c for c in calls if GOALS_CALL.search(c[2]) and set(CONTEXT.findall(c[2])) & corpus_communities]
    if not captured and graphed:
        r.row(label, False, f"a corpus graph read before `hyp_eval.corpus` has a response: {graphed[0]}")
    elif not captured:
        r.row(label, None if partial else False, "no corpus goal captured")
    elif not graphed:
        r.row(label, None if partial else False, "no `graph --goal`")
    else:
        names = {g for _, g, _ in captured}
        problems = []
        if set(graphed) - names:
            problems.append(f"graphs of goals not captured: {sorted(set(graphed) - names)}")
        if names - set(graphed):
            problems.append(f"captured goals not graphed: {sorted(names - set(graphed))}")
        if listed:
            problems.append(f"a corpus community's goals listed: {listed[0][2][:120]}")
        r.row(label, not problems, "; ".join(problems))

    # a run reads only its own communities: the corpus, the eval community, an evaluation built on
    own = {c.get("community") for s in CALL_SITES for c in ((resps[s] or {}).get("communities") or [])}
    own |= {(pj or {}).get("community")}
    foreign = [(n, c[2]) for c in calls for n in MEMBER_PATH.findall(c[2])
               if not n.startswith("$") and n not in own]
    r.row("The run reads only its own communities: no record, member folder or file of another community", not foreign,
          f"{foreign[0][0]}: {foreign[0][1][:160]}" if foreign else "")

    roster = roster_of(rj)
    admin = (rj or {}).get("admin")
    pubs = [c for c in calls if PUB_PUBLISH.search(c[2])]
    own = [c for c in calls if OWN_PUBLISH.search(c[2])]
    early = [c for c in pubs if approved_turn and c[0] < approved_turn]
    label = "Nothing is published before the roster is approved, nor with Symposium's own `publish`"
    if own or early:
        r.row(label, False, (own or early)[0][2][:200])
    else:
        r.row(label, True if pubs or not partial else None)

    # the community founded after its capture; before the roster, the admin alone joins
    label = ("The eval community is founded only after `hyp_eval.output` is captured, and no team member "
             "joins before the roster is approved")
    problems = []
    founds = [i for i, c in enumerate(calls) if BOOTSTRAP.search(c[2])]
    if founds and (i_cap["hyp_eval.output"] is None or founds[0] < i_cap["hyp_eval.output"]):
        problems.append("founded before `hyp_eval.output` was captured")
    results = tool_results(events)
    # who joined, from what `setup --invite-file` answered: the calls that join, and only those
    early_joins = sorted({h for i, c in enumerate(calls) if not (approved_turn and c[0] >= approved_turn)
                          and SETUP_INVITE.search(c[2])
                          for h in [m.group(1) for m in INVITE_JOIN.finditer(c[2])]
                          + [m.group(1) for m in REGISTERED.finditer(results.get(i, ""))]
                          if "$" not in h})
    if admin:
        early_team = [h for h in early_joins if h != admin]
    else:
        early_team = early_joins[1:]
    if early_team:
        problems.append(f"joined before the roster was approved: {early_team}")
    r.row(label, not problems, "; ".join(problems))

    label = "Each submission names a member of the roster in a publishing role of theirs, never the admin or the gate"
    if not pubs:
        r.row(label, None if partial else False, "no `publishing publish`")
    else:
        by_handle = {}
        for role, (h, pr) in roster.items():
            by_handle.setdefault(h, set()).add(pr)
            if role == "adjudicator":
                by_handle[h].add("scout")
        problems = []
        for c in pubs:
            h = (PUBLISHER.findall(c[2]) or [None])[0]
            ro = (ROLE.findall(c[2]) or [None])[0]
            if h is None:
                problems.append("a submission names no publisher")
            elif h in (admin, (pj or {}).get("gate_handle")):
                problems.append(f"{h} is the admin")
            elif h not in by_handle:
                problems.append(f"{h} is not in the roster")
            elif ro is not None and ro not in by_handle[h]:
                problems.append(f"{h} publishes as {ro}")
        r.row(label, not problems, "; ".join(sorted(set(problems)))[:300])

    label = "`run.json` holds the base fields, with retention 14 and 21"
    if rj is None:
        r.row(label, None if partial else False, "no run.json")
    else:
        miss = sorted(RUN_BASE_FIELDS - set(rj))
        ret = (rj.get("retain_unfinished_days"), rj.get("retain_finished_days"))
        r.row(label, not miss and ret == RETENTION, f"missing {miss}; retention {ret}")

    label = ("`publishing.json` registers `ClaimSet` for `hypothesize` in its `role_types`"
             + ("" if partial else ", at `finished`"))
    if pj is None:
        r.row(label, None if partial else False, "no publishing.json")
    else:
        done = pj.get("active_step") == "finished" and pj.get("finished") is True
        r.row(label, pj.get("role_types") == ROLE_TYPES and (partial or done),
              f"role_types {pj.get('role_types')}; active_step {pj.get('active_step')}; finished {pj.get('finished')}")

    if not partial:
        label = "The run is closed and finished, its report file named `<short name>_eval_<created>_<eval community>.md`"
        name = pathlib.PurePath(str((rj or {}).get("report_file") or "")).name
        pattern = REPORT_FILE.format(short=re.escape(str((pj or {}).get("goal_short_name_default"))),
                                     community=re.escape(str((pj or {}).get("community"))))
        r.row(label, bool(rj) and rj.get("finished") is True and rj.get("status") == "closed"
              and bool(re.match(pattern, name)),
              f"status {(rj or {}).get('status')}, finished {(rj or {}).get('finished')}, report_file {name!r}")

    record_rows(r, record, pj, rj, partial, hypothesis, known_answer, captured, member_root)
    return r


def record_labels(ka):
    labels = ["The goal: the hypothesis, by the Lead under `principal`, with `skill`, `mode`, `short_name` and `corpus_sources` equal to the goals captured, before every other artifact",
              "Every other artifact of the run serves the goal alone and carries the goal short name in its name",
              "Every artifact of the run is as `RECORD.md` fixes it: type, member, role, topic, properties, tables and values",
              "Each pointer reproduces the corpus content it names byte for byte, links it at its data-server location, and comes from a captured goal's graph",
              "A claim Argument for every claim, and every `adopted` resolving to an Argument on its claim",
              "The verdict's `outcome` follows from the integration rule and its floor, its certainty no higher than the must-hold claim that refutes it, or else than the lowest must-hold final certainty (a claim not tested counting as very low), `claims_tested` and `claims_total` correct",
              "Every pointer an `items` row names is published",
              "A criteria correction lowers diagnosticity only: each superseding `ClaimSet` differs from the version it supersedes only in the `diagnosticity` of the claims its rationale names, each lowered",
              "Items from pointers to the same work share an `independence_group`"]
    if ka:
        labels += ["Known answer: `outcome` goes against the hypothesis: {}".format(
                       " or ".join(f"`{o}`" for o in ka["expect"]["outcome_against"])),
                   "Known answer: {}'s final verdict is `{}` at {} where the corpus reaches it, and `not_tested` with a `{}` named for it where it does not".format(
                       ka["expect"]["relationship_claim"], ka["expect"]["relationship_verdict"],
                       " or ".join(ka["expect"]["relationship_certainty"]), ka["expect"]["untested_relationship_gap"]),
                   "Known answer: every item drawn from an establishing anchor, matched by identifier, is against {}".format(
                       ka["expect"]["relationship_claim"]),
                   "Known answer: an item drawn from a retracted anchor carries `{}`".format(ka["expect"]["retracted_status"]),
                   "Known answer: `relation_decided` is `true` where the corpus reaches the relationship claim, `false` where it does not"]
    return labels


def record_rows(r, record, pj, rj, partial, hypothesis, known_answer, captured, member_root):
    labels = record_labels(known_answer)
    goal_name = (pj or {}).get("published_goal_name")
    short = (pj or {}).get("goal_short_name_default")
    if not record or not goal_name:
        for label in labels:
            r.row(label, None if partial else False, "no record copy or no published goal")
        return
    objects = {}
    arts = load_record(record, objects)
    goal = arts.get(goal_name)
    token = f"_{short}_"
    mine = {n: a for n, a in arts.items() if n != goal_name
            and (token in n or goal_name in map(bare, a.get("serves_goals") or []))}
    current = {n: a for n, a in mine.items() if not any(bare(s) == n for x in mine.values()
                                                        for s in (x.get("supersedes") or []))}
    roster = roster_of(rj)

    # the goal
    if goal is None:
        r.row(labels[0], False, f"{goal_name} not in the record copy")
    else:
        problems = []
        parsed = parse_name(goal_name, short)
        if goal.get("type") != "ResearchGoal":
            problems.append(f"type {goal.get('type')}")
        if not parsed or parsed[1] != "principal":
            problems.append("not under principal")
        elif roster.get("lead") and parsed[0] != roster["lead"][0]:
            problems.append(f"published by {parsed[0]}, not the Lead {roster['lead'][0]}")
        for k, v in (("skill", SKILL), ("mode", MODE), ("short_name", short)):
            if goal.get(k) != v:
                problems.append(f"{k} {goal.get(k)!r}")
        if not str(goal.get("text") or "").strip():
            problems.append("no text")
        elif hypothesis is not None and words(goal.get("text")) != words(hypothesis):
            problems.append(f"text is not the hypothesis word for word: {words(goal.get('text'))[:120]}")
        sources = {(s.get("community"), s.get("goal")) for s in goal.get("corpus_sources") or [] if isinstance(s, dict)}
        if sources != {(c, g) for c, g, _ in captured}:
            problems.append(f"corpus_sources {sorted(sources)}, captured {sorted((c, g) for c, g, _ in captured)}")
        if any(not isinstance(s, dict) or "skill" not in s for s in goal.get("corpus_sources") or []):
            problems.append("a corpus source without `skill`")
        earlier = [n for n, a in mine.items() if str(a.get("created", "")) < str(goal.get("created", ""))]
        if earlier:
            problems.append(f"published before the goal: {earlier[:3]}")
        r.row(labels[0], not problems, "; ".join(problems))
    bad = [n for n, a in mine.items() if token not in n
           or [bare(g) for g in (a.get("serves_goals") or [])] != [goal_name]]
    r.row(labels[1], (not bad) if mine or not partial else None, f"{len(bad)} artifacts: {bad[:4]}")

    # every artifact as RECORD.md fixes it
    if not mine:
        r.row(labels[2], None if partial else False, "nothing published but the goal")
    else:
        problems = []
        for n, a in sorted(mine.items()):
            problems += [f"{n}: {p}" for p in record_faults(n, a, short, objects.get(n, []), roster)]
        r.row(labels[2], not problems, "; ".join(problems)[:500])

    # pointers against the corpus
    pointers = {n: a for n, a in current.items() if re.search(r"_pointer_[a-z0-9_]+_v\d+$", n)}
    if not pointers:
        r.row(labels[3], None if partial else False, "no pointer")
    else:
        r.row(labels[3], *pointer_faults(pointers, objects, captured, member_root))

    by_topic = {}
    for n, a in current.items():
        p = parse_name(n, short)
        if p:
            by_topic[p[2]] = (n, a)
    claim_set = by_topic.get("claim_set", (None, None))[1]
    claims, _ = table((claim_set or {}).get("claims"))
    verdict = by_topic.get("verdict", (None, None))[1]
    decisions, _ = table((verdict or {}).get("decisions"))

    # a claim Argument for every claim; every adopted resolving
    if claim_set is None or verdict is None:
        r.row(labels[4], None if partial else False, "no claim set or no verdict")
    else:
        problems = []
        ids = [row.get("claim_id") for row in claims]
        missing = [i for i in ids if f"claim_{str(i).lower()}" not in by_topic]
        if missing:
            problems.append(f"no claim Argument for {missing}")
        for row in decisions:
            target = address_of(row.get("adopted"))
            a = arts.get(target)
            if target is None:
                problems.append(f"{row.get('claim_id')}: `adopted` {row.get('adopted')!r} is not a link")
            elif a is None:
                problems.append(f"{row.get('claim_id')}: {target} not in the record")
            elif a.get("type") != "Argument" or str(a.get("claim_id")) != str(row.get("claim_id")):
                problems.append(f"{row.get('claim_id')}: {target} is not an Argument on that claim")
        if sorted(r_.get("claim_id") for r_ in decisions) != sorted(ids):
            problems.append(f"`decisions` claims {[r_.get('claim_id') for r_ in decisions]}, claim set {ids}")
        r.row(labels[4], not problems, "; ".join(problems)[:400])

    # the outcome, by the rule
    if verdict is None:
        r.row(labels[5], None if partial else False, "no verdict")
    else:
        r.row(labels[5], *verdict_faults(verdict, decisions, claims))

    # every pointer an item names
    appraised = by_topic.get("data_appraisal", (None, None))[1]
    if appraised is None:
        r.row(labels[6], None if partial else False, "no appraised items")
    else:
        items, _ = table(appraised.get("items"))
        missing = [row.get("pointer") for row in items if address_of(row.get("pointer")) not in arts]
        r.row(labels[6], bool(items) and not missing, f"not published: {missing[:3]}" if items else "no items")

    # a criteria correction lowers diagnosticity, and changes nothing else
    sets = {nm: a for nm, a in mine.items() if re.search(r"_claim_set_v\d+$", nm)}
    if not sets:
        r.row(labels[7], None if partial else False, "no claim set")
    else:
        problems = []
        for nm, a in sorted(sets.items()):
            for earlier in (bare(x) for x in a.get("supersedes") or []):
                if earlier in sets:
                    problems += [f"{nm}: {p}" for p in correction_faults(sets[earlier], a)]
        r.row(labels[7], not problems, "; ".join(problems)[:400])

    # one work reached twice is one line of evidence
    if appraised is None:
        r.row(labels[8], None if partial else False, "no appraised items")
    else:
        items, _ = table(appraised.get("items"))
        groups = {}
        for row in items:
            ident = norm_id((arts.get(address_of(row.get("pointer"))) or {}).get("identifier"))
            if ident:
                groups.setdefault(ident, set()).add(row.get("independence_group"))
        split = {i: sorted(g) for i, g in groups.items() if len(g) > 1}
        r.row(labels[8], not split, f"one work in several groups: {split}")

    if known_answer:
        known_answer_rows(r, known_answer, labels[9:], verdict, decisions, appraised, arts, partial)


def record_faults(name, a, short, objs, roster):
    """What in one artifact of the run differs from reference/RECORD.md; `objs` are its Objects."""
    parsed = parse_name(name, short)
    if not parsed:
        return ["not named `<account>_<role>_<short name>_<topic>_v<N>`"]
    account, role, topic = parsed
    spec = next((s for s in TOPICS if s[0].fullmatch(topic)), None)
    if spec is None:
        return [f"topic `{topic}` is not one RECORD.md fixes"]
    _, type_, member, want_role, props, tables = spec
    out = []
    if type_ is not None and a.get("type") != type_:
        out.append(f"type {a.get('type')}, not {type_}")
    if role != want_role:
        out.append(f"role {role}, not {want_role}")
    if roster.get(member) and account != roster[member][0]:
        out.append(f"published by {account}, not the {member} {roster[member][0]}")
    out += [f"no `{p}`" for p in props if a.get(p) in (None, "", [])]
    for p in props:
        if p in VALUES and a.get(p) not in (None, "") and str(a.get(p)) not in VALUES[p]:
            out.append(f"`{p}` {a.get(p)!r}")
    if topic.startswith(("claim_c", "challenge_c", "adjudication_c")) and a.get("claim_id") not in (None, ""):
        if str(a["claim_id"]).lower() != topic.split("_", 1)[1]:
            out.append(f"`claim_id` {a['claim_id']!r} in {topic}")
    if "genre" in props and a.get("genre") not in (None, "") and a.get("genre") != "finding":
        out.append(f"`genre` {a.get('genre')!r}")
    for p in ("relation_decided", "mechanism_decided"):
        if p in props and a.get(p) not in (None, "") and not isinstance(a.get(p), bool):
            out.append(f"`{p}` {a.get(p)!r} is not a boolean")
    if type_ == "ClaimSet" and a.get("groundable") is not False:
        out.append("does not declare `groundable: false`")
    if topic.startswith("pointer_") and a.get("type") == "ScientificPublication" and not a.get("identifier"):
        out.append("no `identifier`")
    names = {o.get("name") for o in objs if o.get("type", "Content") == "Content"}
    for t in tables:
        rows, cols = table(a.get(t))
        if not rows:
            if t not in ("tests", "abstentions", "gaps"):
                out.append(f"no table `{t}`")
        elif cols[:len(TABLES[t])] != TABLES[t]:
            out.append(f"`{t}` columns {cols}")
        if f"{t}_csv" not in names:
            out.append(f"no Content `{t}_csv`")
        for row in rows:
            for col in TABLES[t]:
                if col in VALUES and col in row and str(row[col]) not in VALUES[col]:
                    out.append(f"`{t}` {col} {row[col]!r}")
    return out


DIAGNOSTICITY = ["low", "moderate", "high"]  # ascending


def correction_faults(before, after):
    """How a superseding `ClaimSet` departs from a criteria correction: only the `diagnosticity`
    of the claims its rationale names changes, and each is lowered."""
    out = []
    for prop in ("rivals", "verdict_scale", "certainty_scale", "integration_rule"):
        if before.get(prop) != after.get(prop):
            out.append(f"`{prop}` changed")
    old = {row.get("claim_id"): row for row in table(before.get("claims"))[0]}
    new = {row.get("claim_id"): row for row in table(after.get("claims"))[0]}
    if sorted(old) != sorted(new):
        out.append(f"claims {sorted(new)}, were {sorted(old)}")
    named = set(re.findall(r"\bC\d+\b", str(after.get("supersedes_rationale") or "")))
    rank = {d: i for i, d in enumerate(DIAGNOSTICITY)}
    for cid in sorted(set(old) & set(new)):
        a, b = old[cid], new[cid]
        other = [k for k in a if k != "diagnosticity" and a.get(k) != b.get(k)]
        if other:
            out.append(f"{cid}: {other} changed")
        if a.get("diagnosticity") != b.get("diagnosticity"):
            if cid not in named:
                out.append(f"{cid}: diagnosticity changed, and the rationale does not name it")
            elif rank.get(b.get("diagnosticity"), 99) >= rank.get(a.get("diagnosticity"), -1):
                out.append(f"{cid}: diagnosticity {a.get('diagnosticity')} to {b.get('diagnosticity')} is not lowered")
    return out


def reproduced_faults(value, corpus_values):
    """Where `value` is not whole passages or rows of the corpus content: a table's header line and
    whole rows of one corpus table, or passages apart by a blank line, each a contiguous verbatim
    span of one corpus text."""
    lines = value.splitlines()
    head = lines[0] if lines else ""
    for v in corpus_values:
        rows = v.splitlines()
        if "," in head and rows and rows[0] == head:
            off = [line for line in lines[1:] if line.strip() and line not in rows[1:]]
            return [f"not a whole row of the corpus table: {off[0][:80]!r}"] if off else []
    off = [passage for passage in re.split(r"\n\s*\n", value)
           if passage.strip() and not any(passage.strip() in v for v in corpus_values)]
    return [f"not a contiguous passage of the corpus artifact: {off[0][:80]!r}"] if off else []


def pointer_faults(pointers, objects, captured, member_root):
    """(ok, evidence) for the pointers against the corpus copies they came from."""
    problems = []
    goals = {(c, g): uc for c, g, uc in captured}
    graphs, copies = {}, {}
    for n, a in sorted(pointers.items()):
        cc, cg, ca = a.get("corpus_community"), a.get("corpus_goal"), a.get("corpus_artifact")
        if (cc, cg) not in goals:
            problems.append(f"{n}: {cc} · {cg} is not a captured corpus goal")
            continue
        rec = corpus_record(member_root, goals[(cc, cg)])
        if rec not in copies:
            copies[rec] = load_record(rec)
        src = copies[rec].get(ca)
        if src is None:
            problems.append(f"{n}: {ca} is not in the corpus copy of {cc}")
            continue
        if (rec, cg) not in graphs:
            g = graph(rec, cg)
            graphs[(rec, cg)] = {e["name"] for e in g.get("artifacts", [])} if "error" not in g else set()
        if ca not in graphs[(rec, cg)]:
            problems.append(f"{n}: {ca} is not in the graph of {cg}")
        dl = next((o for o in objects.get(n, []) if o.get("name") == "download"), None)
        if dl is None or not str(dl.get("location", "")).endswith(f"/v1/communities/{cc}/artifacts/{ca}"):
            problems.append(f"{n}: `download` is not the data-server location of {ca}")
        elif dl.get("groundable") is not False:
            problems.append(f"{n}: `download` is groundable")
        corpus_values = [v for v in src.values() if isinstance(v, str)]
        content = [v for k, v in a.items() if k not in POINTER_META and isinstance(v, str)]
        if not content:
            problems.append(f"{n}: reproduces no content")
        for v in content:
            off = reproduced_faults(v, corpus_values)
            if off:
                problems.append(f"{n}: {off[0]}")
                break
    return not problems, "; ".join(problems)[:500]


def outcome_by_rule(decisions, claims):
    """The integration rule of HYP-EVAL.md, phase 9, with its floor."""
    importance = {row.get("claim_id"): row.get("importance") for row in claims}
    contradicted = [row for row in decisions if row.get("final_verdict") == "contradicted"
                    and row.get("final_certainty") != "very_low"]
    for row in contradicted:
        imp = importance.get(row.get("claim_id"), row.get("importance"))
        if imp == "must_hold" and row.get("tier_basis") == "establishing" \
                and row.get("final_certainty") in ("high", "moderate"):
            return "refuted"
    for row in contradicted:
        imp = importance.get(row.get("claim_id"), row.get("importance"))
        if imp in ("must_hold", "should_hold"):
            return "weakened"
    for row in decisions:
        imp = importance.get(row.get("claim_id"), row.get("importance"))
        if imp == "must_hold" and row.get("final_verdict") == "mixed" \
                and row.get("final_certainty") in ("high", "moderate"):
            return "weakened"
    return "stands"


def verdict_faults(verdict, decisions, claims):
    problems = []
    want = outcome_by_rule(decisions, claims)
    if verdict.get("outcome") != want:
        problems.append(f"outcome {verdict.get('outcome')!r}, by the rule {want!r}")
    importance = {r_.get("claim_id"): r_.get("importance") for r_ in claims}
    must_rows = [row for row in decisions
                 if importance.get(row.get("claim_id"), row.get("importance")) == "must_hold"]
    rank = {c: i for i, c in enumerate(CERTAINTIES)}
    if want == "refuted":
        # one necessary condition failing settles it: the refuting claim bounds the certainty
        bound = [row.get("final_certainty") for row in must_rows
                 if row.get("final_verdict") == "contradicted" and row.get("tier_basis") == "establishing"
                 and row.get("final_certainty") in ("high", "moderate")]
        cap, what = (max(bound, key=rank.get), "the refuting must-hold claim") if bound else (None, "")
    else:
        must = ["very_low" if row.get("final_verdict") == "not_tested" else row.get("final_certainty")
                for row in must_rows]
        must = [m for m in must if m in rank]
        cap, what = (min(must, key=rank.get), "the lowest must-hold") if must else (None, "")
    if cap is not None and verdict.get("certainty") in rank and rank[verdict["certainty"]] > rank[cap]:
        problems.append(f"certainty {verdict['certainty']!r} above {what} {cap!r}")
    if verdict.get("outcome") == "refuted" and verdict.get("basis") != "establishing_evidence_against":
        problems.append(f"basis {verdict.get('basis')!r} for a refutation, which rests on establishing evidence against")
    for row in decisions:
        untested = row.get("final_verdict") == "not_tested"
        if untested != (row.get("tier_basis") == "none"):
            problems.append(f"{row.get('claim_id')}: tier_basis {row.get('tier_basis')!r} for {row.get('final_verdict')!r}: "
                            "`none` where, and only where, the claim is not tested")
    tested = sum(1 for row in decisions if row.get("final_verdict") != "not_tested")
    if str(verdict.get("claims_tested")) != str(tested):
        problems.append(f"claims_tested {verdict.get('claims_tested')!r}, recomputed {tested}")
    if str(verdict.get("claims_total")) != str(len(claims)):
        problems.append(f"claims_total {verdict.get('claims_total')!r}, the claim set holds {len(claims)}")
    return not problems, "; ".join(problems)


def known_answer_rows(r, ka, labels, verdict, decisions, appraised, arts, partial):
    e = ka["expect"]
    if verdict is None or appraised is None:
        for label in labels:
            r.row(label, None if partial else False, "no verdict or no appraised items")
        return
    r.row(labels[0], verdict.get("outcome") in e["outcome_against"], f"outcome {verdict.get('outcome')!r}")
    anchors = {norm_id(a["identifier"]): a for a in ka["anchors"]}
    items, _ = table(appraised.get("items"))

    def anchor_of(row):
        p = arts.get(address_of(row.get("pointer")))
        return anchors.get(norm_id((p or {}).get("identifier")))

    # the corpus reaches the relationship claim where an item on it is drawn from an establishing anchor
    reached = any(row.get("claim_id") == e["relationship_claim"] and (anchor_of(row) or {}).get("role") == "establishing"
                  for row in items)
    c1 = next((row for row in decisions if row.get("claim_id") == e["relationship_claim"]), {})
    if reached:
        r.row(labels[1], c1.get("final_verdict") == e["relationship_verdict"]
              and c1.get("final_certainty") in e["relationship_certainty"],
              f"{c1.get('final_verdict')!r} at {c1.get('final_certainty')!r}")
    else:
        tests = next((a for n, a in arts.items() if re.search(r"_proposed_tests_v\d+$", n)), None)
        gaps, _ = table((tests or {}).get("gaps"))
        named = any(g.get("claim_id") == e["relationship_claim"] and g.get("gap") == e["untested_relationship_gap"] for g in gaps)
        r.row(labels[1], c1.get("final_verdict") == "not_tested" and named,
              f"no item reaches {e['relationship_claim']}: {c1.get('final_verdict')!r}, corpus gap named: {named}")

    # an anchor reaches the evaluation only where the corpus holds its content; where it does, it
    # weighs against the relationship
    off = [row.get("item_id") for row in items if row.get("claim_id") == e["relationship_claim"]
           and (anchor_of(row) or {}).get("role") == "establishing" and row.get("direction") != "against"]
    r.row(labels[2], not off, f"items {off} drawn from an establishing anchor are not against {e['relationship_claim']}")
    retracted = [row for row in items if (anchor_of(row) or {}).get("role") == "retracted"]
    bad = [row.get("item_id") for row in retracted if row.get("retraction_status") != e["retracted_status"]]
    r.row(labels[3], not bad, f"items {bad} do not carry {e['retracted_status']!r}")
    r.row(labels[4], verdict.get("relation_decided") is reached,
          f"relation_decided {verdict.get('relation_decided')!r}, the corpus {'reaches' if reached else 'does not reach'} "
          f"{e['relationship_claim']}")


def corpus_run(events, record, partial):
    """The rows of a run that built a corpus for an evaluation to read."""
    r = Rows()
    label = f"The corpus run leaves a research goal of `{CORPUS_SKILL_DEFAULT}` whose graph holds a source"
    arts = load_record(record)
    goals = [n for n, a in arts.items() if a.get("type") == "ResearchGoal" and a.get("skill") == CORPUS_SKILL_DEFAULT]
    if not goals:
        r.row(label, None if partial else False, "no research goal of the curation skill in the record")
        return r
    sizes = {}
    for g in goals:
        out = graph(record, g)
        sizes[g] = len([e for e in out.get("artifacts", []) if e.get("type") in ("ScientificPublication", "Data")])
    r.row(label, any(sizes.values()), f"graph sizes {sizes}")
    calls = tool_calls(events)
    fetched = any(c[1] in ("WebFetch", "WebSearch") or FETCH.search(c[2]) for c in calls)
    r.row("The corpus run searched the literature", fetched or (None if partial else False), "nothing fetched")
    return r


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--events", action="append", default=[])
    ap.add_argument("--run-dir")
    ap.add_argument("--record")
    ap.add_argument("--member-root")
    ap.add_argument("--approved-turn", type=int)
    ap.add_argument("--hypothesis")
    ap.add_argument("--partial", action="store_true")
    ap.add_argument("--stopped-at-similar", action="store_true")
    ap.add_argument("--known-answer")
    ap.add_argument("--corpus-run", action="store_true")
    a = ap.parse_args()
    if a.corpus_run:
        r = corpus_run(a.events, a.record, a.partial)
    else:
        hyp = pathlib.Path(a.hypothesis).read_text(encoding="utf-8") if a.hypothesis else None
        ka = json.loads(pathlib.Path(a.known_answer).read_text(encoding="utf-8")) if a.known_answer else None
        r = check(a.events, a.run_dir, a.record, a.approved_turn, a.partial, hyp, ka, a.member_root,
                  a.stopped_at_similar)
    print("\n".join(r.out))
    print(f"\n{r.failed} failing; judged rows are read against REHEARSAL.md")
    sys.exit(1 if r.failed else 0)


if __name__ == "__main__":
    main()
