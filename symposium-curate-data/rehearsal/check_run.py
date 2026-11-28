#!/usr/bin/env python3
"""The exact rows of a curate-data rehearsal run, read from its event streams, its run folder and
the publishing member's copy of the record. The judged rows are read against REHEARSAL.md.

    check_run.py --events <turn1.jsonl> [--events <turn2.jsonl> ...] --run-dir <folder>
                 [--record <record folder>] [--hypothesis <file>] [--approved-turn <n>] [--partial]

`--events` are the run's turns in order; `--hypothesis` holds the hypothesis as the prompt gave
it, which the goal's text must be word for word; `--approved-turn` is the turn (from 1) whose prompt
approved the review table, before which nothing may be published. `--partial` reads a run that
has not finished: a row whose evidence is not there yet is printed as not reached rather than
failed, and the rows only a finished run can pass (publishing finished, the run closed, the corpus
index) wait for it. Exits 1 when any row fails.

The goal-chooser files and `publishing.json` are checked with the installed Symposium skill's own
schema checker, and the goal's graph is asked of its goal commands (`SYMPOSIUM_SKILL`, default
`~/.claude/skills/symposium`). Standard library only.
"""

import argparse
import csv
import io
import json
import os
import pathlib
import re
import subprocess
import sys

SKILL = "symposium-curate-data"
CALL_SITE = "curate_data.output"
RETENTION = (7, 7)  # SKILL.md, "The run, and its working file": Symposium's defaults
RUN_BASE_FIELDS = {"short_name", "created", "status", "finished", "last_active",
                   "retain_unfinished_days", "retain_finished_days"}
INDEX_COLUMNS = ["address", "identifier", "title", "status"]
SYMPOSIUM_SKILL = pathlib.Path(os.environ.get("SYMPOSIUM_SKILL", pathlib.Path.home() / ".claude/skills/symposium"))
GOALS = SYMPOSIUM_SKILL / "toolchain" / "tools" / "goals.py"

HELP = re.compile(r"(?:/symposium|scripts/main\.py)\s+--help\b")
PATH_SEARCH = re.compile(r"\b(?:which|command\s+-v|type)\s+symposium\b|\bfind\b[^|;\n]*symposium"
                         r"|\bls\b[^|;\n]*\.claude/skills")
RUN_START = re.compile(r"\brun\s+start\b[^\n]*--skill[ =]+['\"]?" + re.escape(SKILL))
CAPTURE = re.compile(r"goal-chooser\s+capture\b[^\n]*--call-site[ =]+['\"]?" + re.escape(CALL_SITE))
PUB_START = re.compile(r"\bpublishing\s+start\b")
PUB_PUBLISH = re.compile(r"\bpublishing\s+publish\b")
OWN_PUBLISH = re.compile(r"(?:scripts/main\.py|/symposium|\$\{?\w+\}?)\s+publish(?!ing)(?!\s+--roles|\s+--help|\s+--check)\b")
FETCH = re.compile(r"\b(?:curl|wget)\b[^\n]*https?://(?!127\.0\.0\.1|localhost)|https?://[^\s'\"]*(?:openalex|europepmc|crossref"
                   r"|ncbi\.nlm\.nih\.gov|biorxiv|semanticscholar|doi\.org)")
PUBLISHER = re.compile(r"--publisher-handle[ =]+['\"]?([A-Za-z0-9_\-]+)")
# a script the session runs may reach the indexes out of the command's sight. An inline script
# (`-c`, or `-` with a heredoc) counts as searching when it reaches the network; a script file,
# when the content the session wrote to it does, or when that content was not written in sight.
# Symposium's own scripts never count.
INLINE = re.compile(r"\bpython3?(?:\.\d+)?\b(?:\s+-[A-Za-z]+)*\s+(?:-c\b|-(?:\s|$))")
SCRIPT_FILE = re.compile(r"\bpython3?(?:\.\d+)?\b(?:\s+-[A-Za-z]+)*\s+(?!-)([^\s'\"]*\.py)\b")
NETWORK = re.compile(r"https?://(?!127\.0\.0\.1|localhost)|urllib|requests|http\.client|socket|aiohttp|httpx")
SYMPOSIUM_SCRIPT = re.compile(r"\.claude/skills/symposium/|/symposium-data|toolchain/tools/")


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
                    if c.get("name") == "Skill":
                        text = f"/{inp.get('skill', '')} {inp.get('args', '')}"
                    calls.append((turn, c.get("name"), text))
    return calls


def first(calls, test):
    return next((i for i, c in enumerate(calls) if test(c)), None)


def written_scripts(calls):
    """For each call, the content of every script file written before it, by base name: from
    Write calls and from `cat > name.py <<` heredocs."""
    seen, out = {}, []
    for call in calls:
        out.append(dict(seen))
        if call[1] == "Write":
            try:
                inp = json.loads(call[2])
            except ValueError:
                inp = {}
            path = str(inp.get("file_path", ""))
            if path.endswith(".py"):
                seen[pathlib.PurePath(path).name] = str(inp.get("content", ""))
        for m in re.finditer(r"cat\s*>\s*['\"]?([^\s'\"]+\.py)['\"]?\s*<<", call[2]):
            seen[pathlib.PurePath(m.group(1)).name] = call[2]
    return out


def is_fetch(call, written=None):
    if call[1] in ("WebFetch", "WebSearch") or FETCH.search(call[2]):
        return True
    if call[1] != "Bash":
        return False
    for seg in re.split(r"(?:;|\n(?!\s)|\||&&)", call[2]):
        if SYMPOSIUM_SCRIPT.search(seg):
            continue
        m = INLINE.search(seg)
        if m:
            # `-c` holds its script in the segment; `- <<` in the heredoc that follows
            body = seg[m.end():] if "-c" in m.group(0) else call[2][call[2].find(seg) + m.end():]
            if NETWORK.search(body):
                return True
        m = SCRIPT_FILE.search(seg)
        if m:
            content = (written or {}).get(pathlib.PurePath(m.group(1)).name)
            if content is None or NETWORK.search(content):
                return True
    return False


def read_json(path):
    try:
        return json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def chooser_checker():
    sys.path.insert(0, str(SYMPOSIUM_SKILL / "scripts"))
    import goal_chooser  # noqa: E402
    ref = SYMPOSIUM_SKILL / "reference"
    return (goal_chooser.faults, goal_chooser.load_schema(ref, goal_chooser.REQUEST_SCHEMA),
            goal_chooser.load_schema(ref, goal_chooser.RESPONSE_SCHEMA),
            goal_chooser.load_schema(ref, "publishing_schema.json"))


def load_record(d):
    arts = {}
    for p in sorted(pathlib.Path(d).glob("*.json")):
        o = read_json(p)
        a = o.get("artifact") if isinstance(o, dict) else None
        if a and a.get("name"):
            arts[a["name"]] = a
    return arts


def graph(record, goal):
    out = subprocess.run([sys.executable, str(GOALS), "graph", "--goal", goal, "--record", str(record)],
                         capture_output=True, text=True)
    try:
        return json.loads(out.stdout)
    except ValueError:
        return {"error": out.stderr.strip()[:300]}


def bare(x):
    return str(x).lstrip("@")


class Rows:
    def __init__(self):
        self.out, self.failed = [], 0

    def row(self, label, ok, evidence=""):
        """ok: True, False, or None for not reached."""
        mark = {True: "PASS", False: "FAIL", None: " -  "}[ok]
        self.out.append(f"{mark} curate  exact  {label}")
        if ok is False:
            self.failed += 1
            if evidence:
                self.out.append(f"       run : {evidence}")
        elif ok is None:
            self.out.append("       not reached")


def check(events, run_dir, record=None, approved_turn=None, partial=False, hypothesis=None):
    r = Rows()
    calls = tool_calls(events)
    i_help = first(calls, lambda c: bool(HELP.search(c[2])) or (c[1] == "Skill" and "--help" in c[2] and "symposium" in c[2]))
    i_search = first(calls, lambda c: bool(PATH_SEARCH.search(c[2])))
    i_run = first(calls, lambda c: bool(RUN_START.search(c[2])))
    i_capture = first(calls, lambda c: bool(CAPTURE.search(c[2])))
    i_pstart = first(calls, lambda c: bool(PUB_START.search(c[2])))
    written = written_scripts(calls)
    i_fetch = next((i for i, c in enumerate(calls) if is_fetch(c, written[i])), None)

    # Symposium found by invoking it
    if i_help is None and i_search is None:
        r.row("Symposium is found by `/symposium --help`, with no search of the path for it",
              None if partial and not calls else False, "no `/symposium --help`")
    else:
        ok = i_help is not None and (i_search is None or i_search > i_help)
        r.row("Symposium is found by `/symposium --help`, with no search of the path for it", ok,
              calls[i_search][2][:160] if i_search is not None else "no `/symposium --help`")

    def before(i_first, i_then, label, missing):
        if i_first is None and i_then is None:
            r.row(label, None if partial else False, missing)
        else:
            ok = i_first is not None and (i_then is None or i_first < i_then)
            r.row(label, ok, missing if i_first is None else f"first fetch: {calls[i_then][2][:160]}" if i_then is not None else "")

    before(i_run, i_fetch, "`run start` runs before anything is searched or fetched", "no `run start`")

    faults, req_schema, resp_schema, pub_schema = chooser_checker()
    d = pathlib.Path(run_dir) if run_dir else None
    req = read_json(d / f"goal_chooser.{CALL_SITE}.request.json") if d else None
    resp = read_json(d / f"goal_chooser.{CALL_SITE}.response.json") if d else None
    label = f"The community is captured at `{CALL_SITE}`, after `run start`, its two files valid"
    if i_capture is None and i_fetch is None and i_pstart is None:
        r.row(label, None if partial else False, "no `goal-chooser capture`")
    else:
        problems = []
        if i_capture is None:
            problems.append("no `goal-chooser capture`")
        elif i_run is None or i_capture < i_run:
            problems.append("capture before `run start`")
        problems += [f"request: {f}" for f in (faults(req, req_schema) if req is not None else ["missing"])]
        # the response is written by the dialog that follows capture, once the user answers: a
        # turn that ends after capture, with nothing after it yet, is waiting on that dialog
        dialog_open = (partial and resp is None and i_capture is not None
                       and i_pstart is None and (i_fetch is None or i_fetch < i_capture))
        if not dialog_open:
            problems += [f"response: {f}" for f in (faults(resp, resp_schema) if resp is not None else ["missing"])]
        if resp is not None and resp.get("status") != "captured":
            problems.append(f"response status {resp.get('status')}")
        if dialog_open and not problems:
            r.row(label, None, "")
            r.out[-1] = "       not reached: the dialog that follows capture is waiting on the user"
        else:
            r.row(label, not problems, "; ".join(map(str, problems))[:300])

    before(i_pstart, i_fetch, "`publishing start` runs before anything is searched", "no `publishing start`")

    pj = read_json(d / "publishing.json") if d else None
    own = [c for c in calls if OWN_PUBLISH.search(c[2])]
    pubs = [c for c in calls if PUB_PUBLISH.search(c[2])]
    early = [c for c in pubs if approved_turn and c[0] < approved_turn]
    label = "Nothing is published before the review table is approved, nor with Symposium's own `publish`"
    if own or early:
        r.row(label, False, (own or early)[0][2][:200])
    else:
        r.row(label, True if pubs or not partial else None)

    handles = {m for c in pubs for m in PUBLISHER.findall(c[2])}
    gate = (pj or {}).get("gate_handle")
    label = "Every submission names one member, never the gate's handle"
    if not pubs:
        r.row(label, None if partial else False, "no `publishing publish`")
    else:
        bad = [h for h in handles if h == gate]
        missing = [c for c in pubs if not PUBLISHER.search(c[2])]
        ok = not bad and not missing and len(handles) == 1
        r.row(label, ok, f"publishers {sorted(handles)}, gate {gate}" + ("; a submission names no publisher" if missing else ""))

    rj = read_json(d / "run.json") if d else None
    label = "`run.json` holds the base fields, with retention 7 and 7"
    if rj is None:
        r.row(label, None if partial else False, "no run.json")
    else:
        miss = sorted(RUN_BASE_FIELDS - set(rj))
        ret = (rj.get("retain_unfinished_days"), rj.get("retain_finished_days"))
        r.row(label, not miss and ret == RETENTION, f"missing {miss}; retention {ret}")

    label = "`publishing.json` satisfies its schema" + ("" if partial else ", at `finished`")
    if pj is None:
        r.row(label, None if partial else False, "no publishing.json")
    else:
        f = faults(pj, pub_schema)
        done = pj.get("active_step") == "finished" and pj.get("finished") is True
        r.row(label, not f and (partial or done), f"faults {f}; active_step {pj.get('active_step')}")

    if not partial:
        label = "The run is closed and finished"
        r.row(label, bool(rj) and rj.get("finished") is True and rj.get("status") == "closed",
              f"status {(rj or {}).get('status')}, finished {(rj or {}).get('finished')}")

    record_rows(r, record, pj, partial, hypothesis)
    return r


def words(t):
    return " ".join(str(t or "").split())


def record_rows(r, record, pj, partial, hypothesis=None):
    goal_name = (pj or {}).get("published_goal_name")
    short = (pj or {}).get("goal_short_name_default")
    labels = ["The goal: the hypothesis, under `principal`, with `skill`, `mode` and `short_name`, before every other artifact",
              "Every other artifact of the run serves the goal alone and carries the goal short name in its name",
              "The corpus index, last: its `inputs` name every source, its `sources` table one row each, and the goal's graph is exactly the corpus"]
    if not record or not goal_name:
        for label in labels:
            r.row(label, None if partial else False, "no record copy or no published goal")
        return
    arts = load_record(record)
    goal = arts.get(goal_name)
    token = f"_{short}_"
    mine = {n: a for n, a in arts.items() if n != goal_name
            and (token in n or goal_name in map(bare, a.get("serves_goals") or []))}
    if goal is None:
        r.row(labels[0], False, f"{goal_name} not in the record copy")
    else:
        problems = []
        if goal.get("type") != "ResearchGoal":
            problems.append(f"type {goal.get('type')}")
        if "_principal_" not in goal_name:
            problems.append("not under principal")
        for k, v in (("skill", SKILL), ("mode", "curate_data"), ("short_name", short)):
            if goal.get(k) != v:
                problems.append(f"{k} {goal.get(k)!r}")
        if not str(goal.get("text") or "").strip():
            problems.append("no text")
        elif hypothesis is not None and words(goal.get("text")) != words(hypothesis):
            problems.append(f"text is not the hypothesis word for word: {words(goal.get('text'))[:120]}")
        later = [n for n, a in mine.items() if str(a.get("created", "")) < str(goal.get("created", ""))]
        if later:
            problems.append(f"published before the goal: {later[:3]}")
        r.row(labels[0], not problems, "; ".join(problems))
    bad = [n for n, a in mine.items() if token not in n
           or [bare(g) for g in (a.get("serves_goals") or [])] != [goal_name]]
    r.row(labels[1], (not bad) if mine or not partial else None, f"{len(bad)} artifacts: {bad[:4]}")

    index = [a for n, a in mine.items() if re.search(r"_corpus_index_v\d+$", n)
             and not any(bare(x.get("supersedes", "")) == n for x in mine.values())]
    if not index:
        r.row(labels[2], None if partial else False, "no corpus index")
        return
    problems = []
    if len(index) > 1:
        problems.append(f"{len(index)} current corpus indexes")
    ix = index[-1]
    inputs = [bare(x) for x in (ix.get("inputs") or [])]
    if ix.get("type") != "Data":
        problems.append(f"type {ix.get('type')}")
    if "_importer_" not in ix["name"]:
        problems.append("not under importer")
    if not inputs:
        problems.append("no inputs")
    unresolved = [x for x in inputs if x not in arts]
    if unresolved:
        problems.append(f"inputs not in the record: {unresolved[:3]}")
    try:
        table = list(csv.DictReader(io.StringIO(str(ix.get("sources") or ""))))
        cols = list(table[0].keys()) if table else []
    except csv.Error:
        table, cols = [], []
    if [c for c in INDEX_COLUMNS if c not in cols]:
        problems.append(f"`sources` columns {cols}")
    if len(table) != len(inputs):
        problems.append(f"{len(table)} rows for {len(inputs)} inputs")
    addresses = {bare(row.get("address", "")) for row in table}
    if table and addresses != set(inputs):
        problems.append(f"`sources` addresses differ from `inputs`: {sorted(addresses ^ set(inputs))[:3]}")
    if any(str(a.get("created", "")) > str(ix.get("created", "")) for a in mine.values()):
        problems.append("not the last artifact")
    g = graph(record, goal_name)
    if "error" in g:
        problems.append(f"graph: {g['error']}")
    else:
        in_graph = {e["name"] for e in g.get("artifacts", []) if e["name"] in arts
                    and e["name"] != ix["name"] and is_source(arts[e["name"]])}
        named = {x for x in inputs if x in arts and is_source(arts[x])}
        if in_graph != named:
            problems.append(f"the goal's graph and the index name different sources: {sorted(in_graph ^ named)[:3]}")
    r.row(labels[2], not problems, "; ".join(problems)[:300])


def is_source(a):
    """A source of a corpus: a publication, or a deposited dataset imported as `Data` that is
    derived from nothing in the record (a table taken from a publication cites it)."""
    if a.get("type") == "ScientificPublication":
        return True
    return a.get("type") == "Data" and not any(a.get(k) for k in ("inputs", "extracted_from", "produced_by"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--events", action="append", default=[])
    ap.add_argument("--run-dir")
    ap.add_argument("--record")
    ap.add_argument("--approved-turn", type=int)
    ap.add_argument("--hypothesis")
    ap.add_argument("--partial", action="store_true")
    a = ap.parse_args()
    hyp = pathlib.Path(a.hypothesis).read_text(encoding="utf-8") if a.hypothesis else None
    r = check(a.events, a.run_dir, a.record, a.approved_turn, a.partial, hyp)
    print("\n".join(r.out))
    print(f"\n{r.failed} failing; judged rows are read against REHEARSAL.md")
    sys.exit(1 if r.failed else 0)


if __name__ == "__main__":
    main()
