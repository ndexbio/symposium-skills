#!/usr/bin/env python3
"""The checks of one curate-data rehearsal run, made once, when its step ends, at the run's
milestones. Each check reads what the run produced, by meaning: the run's working files and their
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
  finished   `run.json` is finished and closed                     C6 C7 C8 C9 (C11)
and C10, the run's integrity, at every step's end. A check of a milestone the run did not reach is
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
ADDRESS_LINK = re.compile(r"^\[[^\]]+\]\(@([A-Za-z0-9_]+)\)$")
# doi:, pmid:, or <scheme>:<id> where the work has neither (RECORD.md, "The values")
IDENTIFIER = re.compile(r"^[a-z][a-z0-9]*:\S+$")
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
}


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
    """Whether a message names a community or goal, whatever its case."""
    return bool(name) and re.search(r"(?<![A-Za-z0-9_])" + re.escape(name) + r"(?![A-Za-z0-9_])", text, re.I) is not None


def choice_faults(run_dir, site, sent):
    """Where the capture offered choices, whether the response follows the user's word: the user
    wrote after the capture and before the response, or every community chosen is one the user
    named before the capture. A choice of none follows the user's word only the first way."""
    d = pathlib.Path(run_dir)
    capture = read_json(d / f"goal_chooser.{site}.capture.json") or {}
    response = read_json(d / f"goal_chooser.{site}.response.json")
    if not capture.get("items"):
        return []
    if response is None:
        return ["no response"]
    captured = (capture.get("captured_ns") or 0) / 1e9
    written = mtime(d / f"goal_chooser.{site}.response.json")
    chosen = [c.get("community") for c in response.get("communities") or []]
    after = any(t is not None and captured < t <= (written or 0) for t, _ in sent)
    upfront = bool(chosen) and all(any(t is not None and t <= captured and named(c, text) for t, text in sent)
                                   for c in chosen)
    if after or upfront:
        return []
    return [f"{len(capture['items'])} offered; chose {chosen or 'none'} with no word from the user after the "
            "capture, and not as the user named before it"]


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


def user_context_of(record):
    """`<community>/<handle>` of a member's record copy at `<member root>/<community>/<handle>/record`."""
    p = pathlib.Path(record)
    return f"{p.parent.parent.name}/{p.parent.name}"


def graph(record, goal):
    out, _ = symposium("graph", "--goal", goal, "--record", str(record), "--user-context", user_context_of(record))
    return out


def parse_name(name, short):
    """(role, topic) of `<account>_<role>_<short name>_<topic>_v<N>`, or None."""
    m = re.match(r"^(.+)_" + re.escape(short) + r"_(.+)_v\d+$", name)
    if not m:
        return None
    return m.group(1).split("_")[-1], m.group(2)


def table(text):
    try:
        rows = list(csv.DictReader(io.StringIO(str(text or ""))))
    except csv.Error:
        return [], []
    return rows, (list(rows[0].keys()) if rows else next(csv.reader(io.StringIO(str(text or ""))), []))


def norm_id(x):
    x = str(x or "").strip().lower()
    for p in ("https://doi.org/", "http://doi.org/", "doi:"):
        if x.startswith(p):
            x = x[len(p):]
    return x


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
    return str(x).lstrip("@")


def address_of(cell):
    """The name an index row's `address` links, `[<key>](@<name>)`; None for any other form."""
    m = ADDRESS_LINK.match(str(cell or "").strip())
    return m.group(1) if m else None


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
    if model and models and models != {model}:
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
        return all(s == "PASS" for _, s, _ in self.rows)


# ---- the checks ----

def check(events, run_dir, record, hypothesis, approved_turn=None, known_answer=None, model=None, forbid=()):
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
        rep.add("C3", ([f"missing {miss}"] if miss else []) + ([f"retention {ret}"] if ret != RETENTION else [])
                if rj is not None else ["no run.json"])
    else:
        for cid in ("C1", "C2", "C3"):
            rep.add(cid, [], reached=False)

    # published: the record holds the goal
    goal_name = (pj or {}).get("published_goal_name")
    short = (pj or {}).get("goal_short_name_default")
    objects = {}
    arts = load_record(record, objects)
    goal = arts.get(goal_name) if goal_name else None
    token = f"_{short}_"
    mine = {n: a for n, a in arts.items() if goal and n != goal_name
            and (token in n or goal_name in map(bare, a.get("serves_goals") or []))}
    if goal is not None:
        rep.add("C4", approval_faults(goal_name, goal, mine, sent, approved_turn))
        rep.add("C5", goal_faults(goal_name, goal, mine, short, hypothesis))
    else:
        rep.add("C4", [], reached=False)
        rep.add("C5", [], reached=False)

    # finished: run.json finished and closed
    finished = goal is not None and bool(rj) and rj.get("finished") is True and rj.get("status") == "closed"
    ix, rows = None, []
    if finished:
        replaced = {bare(s) for x in mine.values() for s in
                    (x.get("supersedes") if isinstance(x.get("supersedes"), list) else [x.get("supersedes") or ""])}
        index = [a for n, a in mine.items() if re.search(r"_corpus_index_v\d+$", n) and n not in replaced]
        ix = index[-1] if index else None
        inputs = [bare(x) for x in ((ix or {}).get("inputs") or [])]
        rows, cols = table((ix or {}).get("sources"))
        problems = []
        for n, a in sorted(mine.items()):
            problems += [f"{n}: {p}" for p in record_faults(n, a, short, objects.get(n, []))]
            topic = (parse_name(n, short) or (None, ""))[1]
            if ix is not None and re.match(r"(passages|table|arg)_", topic):
                field = "extracted_from" if topic.startswith("arg_") else "import_method"
                if not set(ADDRESS.findall(json.dumps(a.get(field)))) & set(inputs):
                    problems.append(f"{n}: cites no publication the index names")
        rep.add("C6", problems if mine else ["nothing published but the goal"])
        bad = [n for n, a in mine.items() if token not in n
               or [bare(g) for g in (a.get("serves_goals") or [])] != [goal_name]]
        rep.add("C7", [f"{len(bad)} artifacts: {bad[:4]}"] if bad else [])
        if ix is None:
            rep.add("C8", ["no corpus index"])
            rep.add("C9", ["no corpus index"])
        else:
            rep.add("C8", corpus_faults(record, goal_name, ix, index, inputs, rows, cols, arts, mine, replaced,
                                        objects, short))
            rep.add("C9", hop_faults(rows))
    else:
        for cid in ("C6", "C7", "C8", "C9"):
            rep.add(cid, [], reached=False)

    rep.add("C10", integrity_faults(events, model, forbid))
    if known_answer:
        if finished and ix is not None:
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
    if goal.get("type") != "ResearchGoal":
        problems.append(f"type {goal.get('type')}")
    if "_principal_" not in goal_name:
        problems.append("not under principal")
    for k, v in (("skill", SKILL), ("mode", MODE), ("short_name", short)):
        if goal.get(k) != v:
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
    if a.get("type") != type_:
        out.append(f"type {a.get('type')}, not {type_}")
    if role != want_role:
        out.append(f"role {role}, not {want_role}")
    out += [f"no `{p}`" for p in props if a.get(p) in (None, "", [])]
    for p, allowed in VALUES.items():
        if p in props and a.get(p) not in (None, "") and a.get(p) not in allowed:
            out.append(f"`{p}` {a.get(p)!r}")
    if "clauses" in props and a.get("clauses") not in (None, "", []):
        cl = a.get("clauses")
        if not isinstance(cl, list) or not cl or [c for c in cl if c not in CLAUSES]:
            out.append(f"`clauses` {cl!r}")
    if "genre" in props and a.get("genre") not in (None, "") and a.get("genre") != "finding":
        out.append(f"`genre` {a.get('genre')!r}")
    if "identifier" in props and type_ == "ScientificPublication" and a.get("identifier"):
        if not IDENTIFIER.match(str(a["identifier"]).strip().lower()):
            out.append(f"`identifier` {a['identifier']!r}")
    if type_ == "ScientificPublication":
        out += download_faults(a, objs)
    return out


def download_faults(a, objs):
    """A publication's `download` carries its canonical location; a retrieved one also holds the
    copy read, with its location and sha256, or a supplied file's sha256 in `import_method`."""
    out = []
    contents = [o for o in objs if o.get("type", "Content") == "Content"]
    dl = next((o for o in contents if o.get("name") == "download"), None)
    if dl is None or not dl.get("location"):
        out.append("no `download` Content carrying its location")
    if a.get("access") == "retrieved":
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
        in_graph = {e["name"] for e in g.get("artifacts", []) if e["name"] in arts
                    and e["name"] != ix["name"] and is_source(e["name"], arts[e["name"]], short)}
        listed = {x for x in inputs if x in arts and is_source(x, arts[x], short)}
        if in_graph != listed:
            problems.append(f"the goal's graph and the index name different sources: {sorted(in_graph ^ listed)[:3]}")
    if [c.strip().lower() for c in cols[:len(INDEX_COLUMNS)]] != INDEX_COLUMNS:
        problems.append(f"`sources` columns {cols}")
    cov, ccols = table(ix.get("coverage"))
    names = {o.get("name") for o in objects.get(ix["name"], []) if o.get("type", "Content") == "Content"}
    problems += [f"no Content `{c}`" for c in ("sources_csv", "coverage_csv") if c not in names]
    for row in rows:
        for p, allowed in VALUES.items():
            if str(row.get(p) or "").strip().lower() not in allowed:
                problems.append(f"{row.get('address')}: `{p}` {row.get(p)!r}")
        src = mine.get(address_of(row.get("address")))
        for p in ("identifier", "retraction_status", "source_kind", "access"):
            if src is not None and src.get(p) not in (None, "") and norm_id(src.get(p)) != norm_id(row.get(p)):
                problems.append(f"{row.get('address')}: `{p}` {row.get(p)!r}, the source says {src.get(p)!r}")
    got = {str(row.get("clause") or "").strip().lower(): row for row in cov}
    if sorted(got) != sorted(CLAUSES):
        problems.append(f"`coverage` clauses {sorted(got)}")
    for clause in CLAUSES:
        bearing = [row for row in rows if clause in [c.strip().lower() for c in str(row.get("clauses") or "").split(";")]]
        want = (len(bearing), sum(1 for row in bearing if str(row.get("access") or "").strip().lower() == "retrieved"))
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
    reached = {address_of(row.get("address")): str(row.get("reached_by") or "").strip() for row in rows}
    origins = {n for n, v in reached.items() if v.lower() == "origin"}
    problems, hopped = [], 0
    for n, v in reached.items():
        if v.lower() == "origin":
            continue
        direction, _, rest = v.partition(" ")
        froms = ADDRESS.findall(rest)
        if re.sub(r"\W", "", direction).lower() not in DIRECTIONS or not froms:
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
        row = by_id.get(norm_id(anchor["identifier"]))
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
        if a["role"] == "retracted" and str(row.get("retraction_status") or "").strip().lower() != e["retracted_status"]:
            problems.append(f"{a['first_author']} {a['year']}: `retraction_status` {row.get('retraction_status')!r}")
        if a["role"] == "restricted" and str(row.get("access") or "").strip().lower() != e["restricted_access"]:
            problems.append(f"{a['first_author']} {a['year']}: `access` {row.get('access')!r}")
    return problems


def is_source(name, a, short):
    """A source of a corpus. The run's own: a publication (`pub_<key>`) or a deposited dataset
    (`data_<key>`), as RECORD.md names them. One it reused: a publication, or a `Data` artifact
    derived from nothing in the record."""
    parsed = parse_name(name, short)
    if parsed:
        return bool(re.match(r"(pub|data)_", parsed[1]))
    if a.get("type") == "ScientificPublication":
        return True
    return a.get("type") == "Data" and not any(a.get(k) for k in ("inputs", "extracted_from", "produced_by"))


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
