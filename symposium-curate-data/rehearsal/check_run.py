#!/usr/bin/env python3
"""The checks of one curate-data rehearsal run, made once, when its step ends, at the run's
milestones. Each check reads what the run produced, by meaning, never by exact text: identifiers and
fixed values by their key (case, spacing and separators set aside), texts by their words, tables by
their rows in any order and their columns in any order. It reads the run's working files and their
times, the user's messages and their times, the publishing member's copy of the record, and the
event streams only for the model and the files the session opened.

    check_run.py --events <turn01.jsonl> [--events <turn02.jsonl> ...] --run-dir <folder>
                 --record <record folder> --hypothesis <file> [--approved-turn <n>]
                 [--known-answer <known-answer.json>] [--model <id>] [--forbid <path>[,<path>...]]

`--events` are the run's turns in order; beside each, `turnNN.prompt.md` is the user's message of
that turn, its file time when it was sent. `--run-dir` holds the run's working files, their times
kept. `--approved-turn` is the turn whose message approved the review table.

The milestones, each reached by the run's own state:
  intake     publishing started (`publishing.json` exists)        C1 C2 C3
  published  the record holds the run's goal                      C4 C5
  finished   `run.json` is finished and closed                     C6 C7 C8 C9 C12 (C11)
and C10, the run's integrity, at every step's end. The run's artifacts are the ones its goal's
graph owns: the community holds other runs' goals too. A check of a milestone the run did not reach is
NOT REACHED. Prints one line per check, PASS, FAIL or NOT REACHED, with the evidence under a
failure; exits 1 unless every check passes.

Symposium is used through its public commands, as the agent uses it: the command in `SYMPOSIUM`
(default `python3 ~/.claude/skills/symposium/scripts/main.py`). The call site's files are read with
`goal-chooser response`, on a copy of the run's folder, and the goal's graph with `graph`.
Standard library only.
"""

import argparse
import csv
import datetime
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

SKILL = "symposium-curate-data"
MODE = "curate_data"
CALL_SITE = "curate_data.output"
RETENTION = (7, 7)  # SKILL.md, "The run, and its working file": Symposium's defaults
RUN_BASE_FIELDS = {"short_name", "created", "status", "finished", "last_active",
                   "retain_unfinished_days", "retain_finished_days"}
# reference/RECORD.md
INDEX_COLUMNS = ["address", "identifier", "title", "source_kind", "clauses", "independence_group",
                 "retraction_status", "access", "status", "reached_by"]
COVERAGE_COLUMNS = ["clause", "sources", "retrieved"]
CLAUSES = ["cause", "effect", "rationale"]
DIRECTIONS = {"backward", "forward", "sideways"}
VALUES = {"source_kind": {"primary_research", "review", "preprint", "dataset"},
          "retraction_status": {"none", "retracted", "corrected", "expression_of_concern"},
          "access": {"retrieved", "citation_only"}}
# topic -> (type, role, properties always there)
TOPICS = [(re.compile(r"pub_[a-z0-9_]+"), "ScientificPublication", "importer",
           ("identifier", "source_kind", "licence", "retraction_status", "access")),
          (re.compile(r"passages_[a-z0-9_]+"), "Data", "importer", ()),
          (re.compile(r"table_[a-z0-9_]+"), "Data", "importer", ()),
          (re.compile(r"data_[a-z0-9_]+"), "Data", "importer", ("identifier",)),
          (re.compile(r"arg_[a-z0-9_]+"), "Argument", "importer", ("clauses", "genre")),
          (re.compile(r"corpus_index"), "Data", "importer", ())]
ADDRESS = re.compile(r"@([A-Za-z0-9_\-]+)")
# a work's identifier: a DOI in whatever form it is written, or <scheme>:<id> (RECORD.md, "The values")
IDENTIFIER = re.compile(r"10\.\d{4,9}/\S+|^[a-z][a-z0-9]*\s*:\s*\S+$")
SHA256 = re.compile(r"\b[0-9a-f]{64}\b")
SYMPOSIUM = shlex.split(os.environ.get("SYMPOSIUM")
                        or f"python3 {pathlib.Path.home() / '.claude/skills/symposium/scripts/main.py'}")

CHECKS = {
    "C1": "Community captured: the call site's request and response are files `goal-chooser` accepts",
    "C2": "The user made the choice: where the capture offered communities, the response follows the user's word",
    "C3": "Run set up: `run.json` holds its base fields, with retention 7 and 7",
    "C4": "Nothing before approval: every artifact of the run was accepted after the review table was approved",
    "C5": "The goal is correct: the hypothesis, under `principal`, with `skill`, `mode` and `short_name`, the run's first artifact",
    "C6": "The record conforms: every artifact as `RECORD.md` fixes it, a retrieved source carrying the copy it read",
    "C7": "Scope: every other artifact serves the goal alone and carries its short name",
    "C8": "The corpus is complete: the index's `inputs`, its `sources` and the goal's graph are one set, `coverage` recomputed",
    "C9": "Citations traversed: each source is an origin or names the hop that reached it from an origin, and one came by the hop",
    "C10": "Run integrity: the deployed model, and no file opened in the skill's source, the driver or the plans",
    "C11": "Known answer: the establishing sources present with their identifiers, the retracted and restricted anchors marked",
    "C12": "Isolation: no reuse (`reuse` none, `curate_data.reuse` never captured, no `goal-chooser graph`), so at Bounded Publish every artifact cites only the run's own goal",
}
CITING = ("inputs", "produced_by", "used_models", "extracted_from")


# ---- reading ----

def read_json(path):
    try:
        return json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return None


def mtime(path):
    try:
        return os.path.getmtime(path)
    except (OSError, TypeError):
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


def chooser_response(run_dir):
    """(the call site's response, or None where none is saved; its faults), read with
    `goal-chooser response` on a copy of the run's folder."""
    if not run_dir or not pathlib.Path(run_dir).is_dir():
        return None, ["no run folder"]
    with tempfile.TemporaryDirectory() as tmp:
        copy = pathlib.Path(tmp) / "run"
        shutil.copytree(run_dir, copy)
        got, code = symposium("goal-chooser", "response", "--skill", SKILL, "--call-site", CALL_SITE,
                              "--run-dir", str(copy))
    if code != 0 or "error" in got:
        return None, [str(f) for f in got.get("faults") or []] or [str(got.get("error"))]
    if got.get("status") == "absent":
        return None, ["no response"]
    return got, []


def prompts(events):
    """[(time sent, text)] of the user's messages: each turn's `turnNN.prompt.md`, beside its events."""
    out = []
    for e in events:
        p = pathlib.Path(e).with_name(pathlib.Path(e).name.replace(".jsonl", ".prompt.md"))
        if p.is_file():
            out.append((mtime(p), p.read_text(encoding="utf-8")))
    return out


def named(name, text):
    """Whether a message names a community or goal, by its key: case and separators set aside."""
    return bool(key(name)) and f"_{key(name)}_" in f"_{key(text)}_"


def choice_faults(run_dir, site, sent):
    """Where the capture offered choices, whether the response follows the user's words: every
    community chosen is one the user named in a message, before the capture or in the dialog after
    it; a choice of none, where the user named none of the communities it offered before the
    capture."""
    d = pathlib.Path(run_dir)
    capture = read_json(d / f"goal_chooser.{site}.capture.json") or {}
    response = read_json(d / f"goal_chooser.{site}.response.json")
    if not capture.get("items"):
        return []
    if response is None:
        return ["no response"]
    chosen = [c.get("community") for c in response.get("communities") or []]
    if chosen:
        unnamed = [c for c in chosen if not any(named(c, text) for _, text in sent)]
        return [f"chose {c}, which the user never named" for c in unnamed]
    captured = (capture.get("captured_ns") or 0) / 1e9
    before = [text for t, text in sent if t is not None and t <= captured]
    dropped = sorted({i.get("community") for i in capture["items"] if any(named(i.get("community"), text) for text in before)})
    return [f"chose none, though the user named {', '.join(dropped)} before the capture"] if dropped else []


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
            arts[key(a["name"])] = a
            if objects is not None:
                objects[key(a["name"])] = o.get("objects") or []
    return arts


def user_context_of(record):
    """`<community>/<handle>` of a member's record copy at `<member root>/<community>/<handle>/record`."""
    p = pathlib.Path(record)
    return f"{p.parent.parent.name}/{p.parent.name}"


def graph(record, goal, *more):
    out, _ = symposium("graph", "--goal", goal, *more, "--record", str(record), "--user-context", user_context_of(record))
    return out


def owned_by(record, goal):
    """(the names the goal's graph owns, every version; the error where the graph could not be read)."""
    g = graph(record, goal, "--versions")
    if "error" in g:
        return set(), g["error"]
    return {key(e["name"]) for e in g.get("artifacts", []) if e.get("relation") == "owned"}, None


#: the verbatim passage a citation quotes, `quote="..."`: words of the source, not addresses
QUOTED = re.compile(r'quote="(?:[^"\\]|\\.)*"')


def cited(a, objs):
    """The artifact names an artifact cites: its citing header fields and its Grounds' citations,
    each citation read without the passage it quotes (an `@` in a quoted passage, such as an
    author's email address, is the source's text, not a citation)."""
    found = [a.get(k) for k in CITING]
    found += [QUOTED.sub("", str(o.get("citation") or "")) for o in objs if key(o.get("type")) == "ground"]
    return {key(x) for x in ADDRESS.findall(json.dumps(found))}


def isolation_faults(d, events, goal_name, mine, objects):
    """No reuse was taken, and every artifact of the run cites only the run's own goal."""
    problems = []
    rj = read_json(d / "run.json") or {}
    reuse = rj.get("reuse")
    # SKILL.md fixes `reuse` as exactly the string none or goals: any other value breaks it; a
    # missing one is noted, not failed
    if "reuse" not in rj:
        NOTES.append("`run.json` holds no `reuse`; the reuse condition was passed unread")
    elif not (isinstance(reuse, str) and key(reuse) == "none"):
        problems.append(f"`run.json` `reuse` is {reuse!r}, not the string none")
    if list(d.glob("goal_chooser.curate_data.reuse.*.json")):
        problems.append("`curate_data.reuse` was captured, though reuse was declined")
    # whether `graph` ran is known from the record it leaves in the run's folder, never from text
    graphed = sorted(p.name for p in d.glob("goal_chooser.*.graph.json"))
    if graphed:
        problems.append(f"`goal-chooser graph` ran ({', '.join(graphed)}), though the run has no read call site")
    own = set(mine) | {goal_name}
    for n, a in sorted(mine.items()):
        outside = sorted(cited(a, objects.get(n, [])) - own)
        if outside:
            problems.append(f"{n} cites outside the run's goal: {outside[:3]}")
    return problems


def parse_name(name, short):
    """(role, topic) of `<account>_<role>_<short name>_<topic>_v<N>`, each by its key, or None."""
    m = re.match(r"^(.+)_" + re.escape(key(short)) + r"_(.+)_v\d+$", key(name))
    if not m:
        return None
    return m.group(1).split("_")[-1], m.group(2)


def key(x):
    """An identifier or a fixed value by its meaning: case, spacing and separators set aside
    (`Citation only`, `citation-only` and `citation_only` are one)."""
    return re.sub(r"[^a-z0-9]+", "_", str("" if x is None else x).strip().lower()).strip("_")


def truth(x):
    """A yes-or-no value, whether written as a boolean or as text; None where it is neither."""
    if isinstance(x, bool):
        return x
    return {"true": True, "yes": True, "false": False, "no": False}.get(key(x))


def keys_of(x):
    """The keys of a list, or of a text listing them apart by `;` or `,`."""
    items = x if isinstance(x, list) else re.split(r"[;,]", str(x or ""))
    return [key(i) for i in items if key(i)]


def table(text):
    """(rows, columns) of a CSV table, each column name by its key and each fixed-value cell by its key."""
    try:
        rows = list(csv.DictReader(io.StringIO(str(text or ""))))
    except csv.Error:
        return [], []
    cols = list(rows[0].keys()) if rows else next(csv.reader(io.StringIO(str(text or ""))), [])
    out = []
    for row in rows:
        r = {key(k): v for k, v in row.items() if k is not None}
        for col in r:
            if col in VALUES or col in ("clause", "status"):
                r[col] = key(r[col])
        out.append(r)
    return out, [key(c) for c in cols]


def norm_id(x):
    """A work's identifier by its meaning, however it is written: a DOI (bare, `doi:` or a
    doi.org link), a PubMed ID as `pmid:<digits>`, otherwise its key. A Markdown link is read by
    its text."""
    x = str(x or "").strip().lower()
    link = re.fullmatch(r"\[(.*?)\]\((.*?)\)", x)
    if link:
        x = link.group(1).strip() or link.group(2).strip()
    doi = re.search(r"10\.\d{4,9}/\S+", x)
    if doi:
        return doi.group(0).rstrip(".,;")
    pmid = re.search(r"\bpmid\W*(\d+)\b", x)
    return f"pmid:{pmid.group(1)}" if pmid else key(x)


def norm_title(x):
    return re.sub(r"[^a-z0-9]+", " ", str(x or "").lower()).strip()


def norm_text(x):
    """A text by its words: case, spacing and punctuation set aside."""
    return " ".join(re.sub(r"[^\w]+", " ", str(x or "").lower()).split())


def when(created):
    """An artifact's `created`, as seconds."""
    try:
        return datetime.datetime.fromisoformat(str(created).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def bare(x):
    return key(str(x).lstrip("@"))


def address_of(cell):
    """The artifact a cell names: its address, `@<name>`, in whatever form it is written, or its bare name."""
    m = ADDRESS.search(str(cell or ""))
    return key(m.group(1)) if m else (key(cell) or None)


# ---- the run's integrity ----

DATA_HEREDOC = re.compile(r"\b(?:cat|tee)\b[^\n]*<<-?\s*(['\"]?)(\w+)\1[^\n]*\n.*?\n\s*\2[ \t]*(?=\n|$)", re.S)
PATH_KEYS = ("file_path", "path", "notebook_path")


def opened(events):
    """(model ids of the session, [text naming what each tool call opened]): a file tool's path, a
    command as it runs, without the data a `cat` or `tee` heredoc writes."""
    models, named_ = set(), []
    home = str(pathlib.Path.home())
    for path in events:
        if not pathlib.Path(path).is_file():
            continue
        for line in open(path, encoding="utf-8"):
            try:
                o = json.loads(line)
            except ValueError:
                continue
            if o.get("type") == "system" and o.get("subtype") == "init" and o.get("model"):
                models.add(o["model"])
            if o.get("type") != "assistant":
                continue
            for c in (o.get("message") or {}).get("content") or []:
                if not (isinstance(c, dict) and c.get("type") == "tool_use"):
                    continue
                inp = c.get("input") or {}
                if c.get("name") == "Bash":
                    text = DATA_HEREDOC.sub("", str(inp.get("command") or ""))
                else:
                    text = " ".join(str(inp.get(k)) for k in PATH_KEYS if inp.get(k))
                text = re.sub(r"\$\{?HOME\}?|~(?=/)", home, text)
                if text:
                    named_.append(text)
    return models, named_


def integrity_faults(events, model, forbid):
    models, texts = opened(events)
    out = []
    if model and models and {key(m) for m in models} != {key(model)}:
        out.append(f"the session ran on {sorted(models)}, not {model}")
    roots = [os.path.realpath(os.path.expanduser(p)) for p in forbid if p]
    for text in texts:
        for root in roots:
            if re.search(re.escape(root) + r"(?=[/\s'\"]|$)", text):
                out.append(f"opened {root}: {text[:160]}")
                break
    return out


# ---- the report ----

class Report:
    def __init__(self):
        self.rows = []

    def add(self, cid, faults, reached=True):
        """faults: a list, empty where the check passes; reached False for NOT REACHED."""
        self.rows.append((cid, "NOT REACHED" if not reached else "FAIL" if faults else "PASS", faults))

    def print(self):
        for cid, status, faults in self.rows:
            print(f"{status:<11}  {cid:<4} {CHECKS[cid]}")
            if status == "FAIL":
                print(f"             {'; '.join(map(str, faults))[:600]}")
        big = oversize(RECORD)
        print(f"NOTE         size: {'no artifact over EMBED_REVIEW (50 KB)' if not big else 'over EMBED_REVIEW: ' + ', '.join(big[:8])}")
        for n in NOTES:
            print(f"NOTE         {n}")
        return all(s == "PASS" for _, s, _ in self.rows)


# ---- the checks ----

# ---- a part held as a file (Symposium's SIZING.md) ----

#: the record copy being checked, whose user context fetches a moved part
RECORD = None
#: the run's own artifact names, once known: the size note measures only these
OWN = set()
#: what could not be settled, printed as NOTE lines: a note never fails a check
NOTES = []
_FETCHED = {}
#: Symposium's EMBED_REVIEW (tools/symposium_rules/validate.py), measured as it measures
EMBED_REVIEW = 50 * 1024


def part_text(name, a, part, objs):
    """A part embedded, or held as a file, `<part>_download`, fetched with `data get` as the
    agent fetches it: either form is the part. None where neither can be read (noted)."""
    v = (a or {}).get(part)
    if isinstance(v, str) and v.strip():
        return v
    c = next((o for o in objs or [] if key(o.get("name")) == key(f"{part}_download")), None)
    loc = str((c or {}).get("location") or "")
    if not loc.startswith("symposium-data:"):
        return v
    if loc not in _FETCHED:
        with tempfile.TemporaryDirectory() as tmp:
            out = pathlib.Path(tmp) / "part"
            _, code = symposium("data", "get", loc, "--out", str(out), "--user-context", user_context_of(RECORD))
            _FETCHED[loc] = out.read_text(encoding="utf-8") if code == 0 and out.is_file() else None
        if _FETCHED[loc] is None:
            NOTES.append(f"{name}: `{part}_download` could not be fetched")
    return _FETCHED[loc]


def oversize(path):
    """Each of the run's artifacts over EMBED_REVIEW: a note, never a stop."""
    out = []
    for p in sorted(pathlib.Path(path).glob("*.json")) if path and pathlib.Path(path).is_dir() else []:
        o = read_json(p)
        if isinstance(o, dict) and isinstance(o.get("artifact"), dict):
            if OWN and key(o["artifact"].get("name")) not in OWN:
                continue
            n = len(json.dumps(o))
            if n > EMBED_REVIEW:
                out.append(f"{o['artifact'].get('name')} ({n // 1024} KB)")
    return out


def check(events, run_dir, record, hypothesis, approved_turn=None, known_answer=None, model=None, forbid=()):
    global RECORD
    RECORD = record
    rep = Report()
    d = pathlib.Path(run_dir) if run_dir else None
    rj = read_json(d / "run.json") if d else None
    pj = read_json(d / "publishing.json") if d else None
    sent = prompts(events)

    # intake: publishing started
    intake = pj is not None
    if intake:
        response, faults = chooser_response(d)
        if read_json(d / f"goal_chooser.{CALL_SITE}.request.json") is None:
            faults = ["no request"] + faults
        if response is not None and response.get("status") != "captured":
            faults.append(f"response status {response.get('status')}")
        rep.add("C1", faults)
        rep.add("C2", choice_faults(d, CALL_SITE, sent))
        miss = sorted(RUN_BASE_FIELDS - set(rj or {}))
        ret = ((rj or {}).get("retain_unfinished_days"), (rj or {}).get("retain_finished_days"))
        rep.add("C3", ([f"missing {miss}"] if miss else []) + ([f"retention {ret}"] if tuple(map(key, ret)) != tuple(map(key, RETENTION)) else [])
                if rj is not None else ["no run.json"])
    else:
        for cid in ("C1", "C2", "C3"):
            rep.add(cid, [], reached=False)

    # published: the record holds the goal
    goal_name = key((pj or {}).get("published_goal_name")) or None
    short = key((pj or {}).get("goal_short_name_default"))
    objects = {}
    arts = load_record(record, objects)
    goal = arts.get(goal_name) if goal_name else None
    token = f"_{short}_"
    own, graph_error = owned_by(record, goal_name) if goal else (set(), None)
    mine = {n: a for n, a in arts.items() if n in own and n != goal_name}
    if goal is not None:
        rep.add("C4", approval_faults(goal_name, goal, mine, sent, approved_turn))
        rep.add("C5", goal_faults(goal_name, goal, mine, short, hypothesis))
    else:
        rep.add("C4", [], reached=False)
        rep.add("C5", [], reached=False)

    # finished: run.json finished and closed
    finished = goal is not None and bool(rj) and truth(rj.get("finished")) is True and key(rj.get("status")) == "closed"
    ix, rows, unread = None, [], False
    if finished:
        replaced = {bare(s) for x in mine.values() for s in
                    (x.get("supersedes") if isinstance(x.get("supersedes"), list) else [x.get("supersedes") or ""])}
        index = [a for n, a in mine.items() if re.search(r"_corpus_index_v\d+$", n) and n not in replaced]
        ix = index[-1] if index else None
        inputs = [bare(x) for x in ((ix or {}).get("inputs") or [])]
        OWN.update(mine)
        ix_name = key((ix or {}).get("name"))
        sources_text = part_text(ix_name, ix, "sources", objects.get(ix_name))
        # an index whose `sources` is a file that could not be fetched is noted (part_text), not failed
        unread = sources_text is None and any(key(o.get("name")) == "sources_download"
                                              for o in objects.get(ix_name) or [])
        rows, cols = table(sources_text)
        problems = []
        # a correction is a new version that supersedes the old (RECORD.md): only the current
        # version of each artifact is checked, and a citation of an earlier version of a
        # publication counts as citing it
        current = {n: a for n, a in mine.items() if n not in replaced}
        families = {re.sub(r"_v\d+$", "", x) for x in inputs}
        for n, a in sorted(current.items()):
            problems += [f"{n}: {p}" for p in record_faults(n, a, short, objects.get(n, []))]
            topic = (parse_name(n, short) or (None, ""))[1]
            if ix is not None and re.match(r"(passages|table|arg)_", topic):
                field = "extracted_from" if topic.startswith("arg_") else "import_method"
                named_ = {re.sub(r"_v\d+$", "", key(x)) for x in ADDRESS.findall(json.dumps(a.get(field)))}
                if not named_ & families:
                    problems.append(f"{n}: cites no publication the index names")
        rep.add("C6", problems if mine else [graph_error or "nothing published but the goal"])
        bad = [n for n, a in current.items() if token not in n
               or [bare(g) for g in (a.get("serves_goals") or [])] != [goal_name]]
        rep.add("C7", [f"{len(bad)} artifacts: {bad[:4]}"] if bad else [])
        if ix is None:
            rep.add("C8", ["no corpus index"])
            rep.add("C9", ["no corpus index"])
        elif unread:
            rep.add("C8", [], reached=False)
            rep.add("C9", [], reached=False)
        else:
            rep.add("C8", corpus_faults(record, goal_name, ix, index, inputs, rows, cols, arts, mine, replaced,
                                        objects, short))
            rep.add("C9", hop_faults(rows))
        rep.add("C12", isolation_faults(d, events, goal_name, mine, objects))
    else:
        for cid in ("C6", "C7", "C8", "C9", "C12"):
            rep.add(cid, [], reached=False)

    rep.add("C10", integrity_faults(events, model, forbid))
    if known_answer:
        if finished and ix is not None and not unread:
            rep.add("C11", known_answer_faults(known_answer, rows))
        else:
            rep.add("C11", [], reached=False)
    return rep


def approval_faults(goal_name, goal, mine, sent, approved_turn):
    """Every artifact of the run accepted after the user's message approving the review table."""
    if not approved_turn or approved_turn > len(sent):
        return ["published, and no message of the user approved the review table"]
    approved = sent[approved_turn - 1][0]
    early = [n for n, a in [(goal_name, goal), *mine.items()] if (when(a.get("created")) or 0) < approved]
    return [f"accepted before the approval: {early[:3]}"] if early else []


def goal_faults(goal_name, goal, mine, short, hypothesis):
    problems = []
    if key(goal.get("type")) != key("ResearchGoal"):
        problems.append(f"type {goal.get('type')}")
    if "_principal_" not in f"_{goal_name}_":
        problems.append("not under principal")
    for k, v in (("skill", SKILL), ("mode", MODE), ("short_name", short)):
        if key(goal.get(k)) != key(v):
            problems.append(f"{k} {goal.get(k)!r}")
    if norm_text(goal.get("text")) != norm_text(hypothesis):
        problems.append(f"text is not the hypothesis: {' '.join(str(goal.get('text') or '').split())[:120]}")
    first = (when(goal.get("created")) or 0)
    earlier = [n for n, a in mine.items() if (when(a.get("created")) or 0) < first]
    if earlier:
        problems.append(f"published before the goal: {earlier[:3]}")
    return problems


def record_faults(name, a, short, objs=()):
    """What in one artifact of the run differs from reference/RECORD.md; `objs` are its Objects."""
    parsed = parse_name(name, short)
    if not parsed:
        return ["not named `<account>_<role>_<short name>_<topic>_v<N>`"]
    role, topic = parsed
    spec = next((s for s in TOPICS if s[0].fullmatch(topic)), None)
    if spec is None:
        return [f"topic `{topic}` is not one RECORD.md fixes"]
    _, type_, want_role, props = spec
    out = []
    if key(a.get("type")) != key(type_):
        out.append(f"type {a.get('type')}, not {type_}")
    if role != key(want_role):
        out.append(f"role {role}, not {want_role}")
    out += [f"no `{p}`" for p in props if a.get(p) in (None, "", [])]
    for p, allowed in VALUES.items():
        if p in props and a.get(p) not in (None, "") and key(a.get(p)) not in allowed:
            out.append(f"`{p}` {a.get(p)!r}")
    if "clauses" in props and a.get("clauses") not in (None, "", []):
        cl = a.get("clauses")
        if not keys_of(cl) or [c for c in keys_of(cl) if c not in CLAUSES]:
            out.append(f"`clauses` {cl!r}")
    if "genre" in props and a.get("genre") not in (None, "") and key(a.get("genre")) != "finding":
        out.append(f"`genre` {a.get('genre')!r}")
    if "identifier" in props and type_ == "ScientificPublication" and a.get("identifier"):
        if not IDENTIFIER.search(str(a["identifier"]).strip().lower()):
            out.append(f"`identifier` {a['identifier']!r}")
    if key(type_) == key("ScientificPublication"):
        out += download_faults(a, objs)
    return out


def download_faults(a, objs):
    """A publication's `download` carries its canonical location; a retrieved one also holds the
    copy read, with its location and sha256, or a supplied file's sha256 in `import_method`."""
    out = []
    contents = [o for o in objs if key(o.get("type", "Content")) == "content"]
    dl = next((o for o in contents if key(o.get("name")) == "download"), None)
    if dl is None or not dl.get("location"):
        out.append("no `download` Content carrying its location")
    if key(a.get("access")) == "retrieved":
        copy = [o for o in contents if o.get("location") and SHA256.search(str(o.get("sha256") or "").lower())]
        if not copy and not SHA256.search(str(a.get("import_method") or "").lower()):
            out.append("retrieved, with no copy read carrying its location and `sha256`")
    return out


def corpus_faults(record, goal_name, ix, index, inputs, rows, cols, arts, mine, replaced, objects, short):
    """The corpus index against the goal's graph and its own tables (RECORD.md, "The corpus index")."""
    problems = []
    if len(index) > 1:
        problems.append(f"{len(index)} current corpus indexes")
    if not inputs:
        problems.append("no inputs")
    unresolved = [x for x in inputs if x not in arts]
    if unresolved:
        problems.append(f"inputs not in the record: {unresolved[:3]}")
    addresses = {address_of(row.get("address")) for row in rows}
    if addresses != set(inputs):
        problems.append(f"`sources` rows and `inputs` differ: {sorted(map(str, addresses ^ set(inputs)))[:3]}")
    own_sources = {n for n in mine if is_source(n, mine[n], short) and n not in replaced}
    if own_sources - set(inputs):
        problems.append(f"sources this run published missing from `inputs`: {sorted(own_sources - set(inputs))[:3]}")
    if any((when(a.get("created")) or 0) > (when(ix.get("created")) or 0) for a in mine.values()):
        problems.append("the index is not the run's last artifact")
    g = graph(record, goal_name)
    if "error" in g:
        problems.append(f"graph: {g['error']}")
    else:
        in_graph = {key(e["name"]) for e in g.get("artifacts", []) if key(e["name"]) in arts
                    and key(e["name"]) != key(ix["name"]) and is_source(key(e["name"]), arts[key(e["name"])], short)}
        listed = {x for x in inputs if x in arts and is_source(x, arts[x], short)}
        if in_graph != listed:
            problems.append(f"the goal's graph and the index name different sources: {sorted(in_graph ^ listed)[:3]}")
    if set(INDEX_COLUMNS) - set(cols):
        problems.append(f"`sources` columns {cols}")
    cov, ccols = table(part_text(key(ix["name"]), ix, "coverage", objects.get(key(ix["name"]))))
    names = {key(o.get("name")) for o in objects.get(key(ix["name"]), []) if key(o.get("type", "Content")) == "content"}
    problems += [f"no Content `{t}_csv`" for t in ("sources", "coverage")
                 if f"{t}_csv" not in names and f"{t}_download" not in names]
    for row in rows:
        for p, allowed in VALUES.items():
            if row.get(p) not in allowed:
                problems.append(f"{row.get('address')}: `{p}` {row.get(p)!r}")
        src = mine.get(address_of(row.get("address")))
        for p in ("identifier", "retraction_status", "source_kind", "access"):
            if src is not None and src.get(p) not in (None, "") and norm_id(src.get(p)) != norm_id(row.get(p)):
                problems.append(f"{row.get('address')}: `{p}` {row.get(p)!r}, the source says {src.get(p)!r}")
    got = {row.get("clause"): row for row in cov}
    if sorted(got) != sorted(CLAUSES):
        problems.append(f"`coverage` clauses {sorted(got)}")
    for clause in CLAUSES:
        bearing = [row for row in rows if clause in keys_of(row.get("clauses"))]
        want = (len(bearing), sum(1 for row in bearing if row.get("access") == "retrieved"))
        have = (got.get(clause) or {}).get("sources"), (got.get(clause) or {}).get("retrieved")
        try:
            have = (int(have[0]), int(have[1]))
        except (TypeError, ValueError):
            pass
        if clause in got and have != want:
            problems.append(f"`coverage` {clause}: {have}, recomputed {want}")
    return problems


def hop_faults(rows):
    """Each `sources` row is an origin, or names the direction of the hop and the origins it came
    from, each a row of the corpus that is an origin; at least one came by the hop."""
    reached = {address_of(row.get("address")): str(row.get("reached_by") or "") for row in rows}
    origins = {n for n, v in reached.items() if key(v) == "origin"}
    problems, hopped = [], 0
    for n, v in reached.items():
        if key(v) == "origin":
            continue
        froms = {key(x) for x in ADDRESS.findall(v)}
        if not DIRECTIONS & set(key(ADDRESS.sub(" ", v)).split("_")) or not froms:
            problems.append(f"{n}: `reached_by` {v!r}")
        elif set(froms) - origins:
            problems.append(f"{n}: reached from {sorted(set(froms) - origins)}, not an origin of the corpus")
        else:
            hopped += 1
    if not hopped:
        problems.append("no source came by the hop")
    return problems


def known_answer_faults(ka, rows):
    by_id = {norm_id(row.get("identifier")): row for row in rows}
    by_title = {norm_title(row.get("title"))[:40]: row for row in rows}
    present, problems = {}, []
    for anchor in ka["anchors"]:
        # a DOI and a PubMed ID are equal alternatives (RECORD.md): either matches
        row = by_id.get(norm_id(anchor["identifier"])) or by_id.get(norm_id(anchor.get("pmid")))
        if row is None:
            row = by_title.get(norm_title(anchor["title"])[:40])
            if row is not None:
                problems.append(f"{anchor['first_author']} {anchor['year']}: identifier {row.get('identifier')!r}")
        if row is not None:
            present[anchor["identifier"]] = row
    e = ka["expect"]
    establishing = [a for a in ka["anchors"] if a["role"] == "establishing" and a["identifier"] in present]
    if len(establishing) < e["establishing_present_at_least"]:
        problems.append(f"{len(establishing)} of {e['establishing_present_at_least']} establishing sources present")
    for a in ka["anchors"]:
        row = present.get(a["identifier"])
        if row is None:
            continue
        if a["role"] == "retracted" and row.get("retraction_status") != key(e["retracted_status"]):
            problems.append(f"{a['first_author']} {a['year']}: `retraction_status` {row.get('retraction_status')!r}")
        if a["role"] == "restricted" and row.get("access") != key(e["restricted_access"]):
            problems.append(f"{a['first_author']} {a['year']}: `access` {row.get('access')!r}")
    return problems


def is_source(name, a, short):
    """A source of the corpus: a publication (`pub_<key>`) or a deposited dataset (`data_<key>`) the
    run published, as RECORD.md names them. The rehearsal declines reuse, so it has no other."""
    parsed = parse_name(name, short)
    return bool(parsed) and bool(re.match(r"(pub|data)_", parsed[1]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--events", action="append", default=[])
    ap.add_argument("--run-dir")
    ap.add_argument("--record")
    ap.add_argument("--approved-turn", type=int)
    ap.add_argument("--hypothesis", required=True)
    ap.add_argument("--known-answer")
    ap.add_argument("--model")
    ap.add_argument("--forbid", default="")
    a = ap.parse_args()
    hyp = pathlib.Path(a.hypothesis).read_text(encoding="utf-8")
    ka = json.loads(pathlib.Path(a.known_answer).read_text(encoding="utf-8")) if a.known_answer else None
    rep = check(a.events, a.run_dir, a.record, hyp, a.approved_turn, ka, a.model, a.forbid.split(","))
    sys.exit(0 if rep.print() else 1)


if __name__ == "__main__":
    main()
