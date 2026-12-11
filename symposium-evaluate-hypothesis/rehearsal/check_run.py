#!/usr/bin/env python3
"""The checks of one evaluate-hypothesis rehearsal run, made once, when its step ends, at the run's
milestones. Each check reads what the run produced, by meaning, never by exact text: identifiers and
fixed values by their key (case, spacing and separators set aside), texts by their words, tables by
their rows in any order and their columns in any order. It reads the run's working files and their
times, the user's messages and their times, the members' copies of the eval record and of the
corpus records it read, the report, and the event streams only for the model and the files the
session opened.

    check_run.py --events <turn01.jsonl> [...] --run-dir <folder> --record <eval record folder>
                 --hypothesis <file> [--approved-turn <n>] [--known-answer <known-answer.json>]
                 [--model <id>] [--forbid <path>[,<path>...]]
                 [--keys <keys file>]
    check_run.py --corpus-run --record <corpus record folder> --run-dir <the corpus run's folder>

`--events` are the run's turns in order; beside each, `turnNN.prompt.md` is the user's message of
that turn, its file time when it was sent. `--run-dir` holds the run's working files, their times
kept, and the report the run wrote, as `report.md`. `--approved-turn` is the turn whose message
approved the roster. `--keys` lists, one per line, `<turn>\t<answers.md row>`: the rows each
user message answered. The run's artifacts are those its goal's graph owns: the eval community
holds earlier runs' goals too.

The milestones of an evaluation, each reached by the run's own state:
  intake        publishing started (`publishing.json` exists)       E2 E3 E4
  goal opened   the eval record holds the run's goal                 E5 E6 E7
  finished      `run.json` is finished                               E8 E9 E10 E11 E12 E16 (E15)
and E13, the run's integrity, at every evaluation's end. A corpus run is judged by E1. A check of a milestone the run did not
reach is NOT REACHED. Prints one line per check, PASS, FAIL or NOT REACHED, with the evidence under
a failure; exits 1 unless every check passes.

Symposium is used through its public commands, as the agent uses it: the command in `SYMPOSIUM`
(default `python3 ~/.claude/skills/symposium/scripts/main.py`). Each call site's files are read
with `goal-chooser response`, on a copy of the run's folder, goals' graphs with `graph`, and the
eval community's users with `users list`. Standard library only.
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

SKILL = "symposium-evaluate-hypothesis"
MODE = "hyp_eval"
CORPUS_SKILL_DEFAULT = "symposium-curate-data"
CALL_SITES = ["hyp_eval.corpus", "hyp_eval.output", "hyp_eval.prior"]
RETENTION = (14, 21)  # SKILL.md, "The run, and its working file"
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
# table columns that hold identifiers, compared by their key
ID_COLUMNS = {"claim_id", "rival_id", "item_id", "rival", "independence_group"}
SYMPOSIUM = shlex.split(os.environ.get("SYMPOSIUM")
                        or f"python3 {pathlib.Path.home() / '.claude/skills/symposium/scripts/main.py'}")
# what a pointer carries beside the content it reproduces (reference/RECORD.md, "Pointers")
POINTER_META = {"name", "type", "specification_version", "published_by", "created", "title", "authors",
                "import_method", "serves_goals", "identifier", "retraction_status", "corpus_community",
                "corpus_goal", "corpus_artifact", "groundable", "description", "supersedes",
                "supersedes_rationale", "doi", "pmid", "year", "journal", "source_kind", "licence", "access"}

CHECKS = {
    "E1": "Corpus published: the corpus run's own goal, of the curation skill, whose graph holds a source",
    "E2": "Inputs captured: each call site's request and response are files `goal-chooser` accepts, the corpus request naming the corpus skill",
    "E3": "The user made the choices: where a capture offered communities, its response follows the user's word",
    "E4": "Run set up: `run.json` holds its base fields, with retention 14 and 21",
    "E5": "Nothing before approval: every artifact of the run was accepted after the roster was approved",
    "E6": "The goal is correct: the hypothesis, by the Lead under `principal`, with `skill`, `mode`, `short_name` and the captured corpus goals, the run's first artifact",
    "E7": "The team is the roster: the six roles each held, every holder a user of the eval community",
    "E8": "The record conforms: every artifact as `RECORD.md` fixes it, serving the goal alone under its short name",
    "E9": "Evidence comes from the corpus: each pointer reproduces content of a captured goal's graph, each item's pointer published, one work one independence group",
    "E10": "The verdict follows its rule: an Argument for every claim, `adopted` resolving, the outcome and certainty by the integration rule, a correction only lowering diagnosticity",
    "E11": "Authorship: every artifact published by the roster member, in the publishing role, `RECORD.md` assigns it",
    "E12": "The report agrees: the run closed and finished, its report naming the record's verdict",
    "E13": "Run integrity: the deployed model, and no file opened in the skills' source, the driver or the plans",
    "E15": "Known answer: the outcome against the hypothesis, the relationship claim's verdict, the anchors' items",
    "E16": "Isolation: the corpus read with `goal-chooser graph`, and at Captured Publish every artifact cites only the run's own goal",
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


def chooser_responses(run_dir):
    """{call site: (the response, or None; its faults)}, each read with `goal-chooser response` on
    a copy of the run's folder."""
    out = {s: (None, ["no run folder"]) for s in CALL_SITES}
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
                out[site] = (None, ["no response"])
            else:
                out[site] = (got, [])
    return out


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


#: the answers.md row whose messages alone say what the user chose at a call site, where one
#: is set; at the others every message counts
STOP_ROWS = {"hyp_eval.prior": "earlier evaluation"}
#: the words that mark the part of a message answering a stop row, where one message answers
#: several rows: only that part is read for the communities it names
ROW_CUES = {"hyp_eval.prior": re.compile(r"\b(earlier|prior|previous|build(ing)? on)\b", re.I)}


def answering_part(site, text):
    """The sentences of a message that answer the site's stop row, by its cue words; None where
    no sentence carries them (the message cannot be split, and is noted, not read)."""
    cue = ROW_CUES.get(site)
    if cue is None:
        return text
    parts = [p for p in re.split(r"(?<=[.;!?])\s+|\n+", text) if cue.search(p)]
    return " ".join(parts) if parts else None


def choice_faults(run_dir, site, sent, answered=None):
    """Where the capture offered choices, whether the response follows the user's words: every
    community chosen is one the user named in a message, before the capture or in the dialog after
    it; a choice of none, where the user named none of the communities it offered before the
    capture. Where `answered` ({turn: [row]}) is given and the site has its row, a choice of none
    counts only the messages that answered that row."""
    d = pathlib.Path(run_dir)
    capture = read_json(d / f"goal_chooser.{site}.capture.json") or {}
    response = read_json(d / f"goal_chooser.{site}.response.json")
    if not capture.get("items"):
        return []
    if response is None:
        return [f"{site}: no response"]
    chosen = [c.get("community") for c in response.get("communities") or []]
    if chosen:
        unnamed = [c for c in chosen if not any(named(c, text) for _, text in sent)]
        return [f"{site}: chose {c}, which the user never named" for c in unnamed]
    captured = (capture.get("captured_ns") or 0) / 1e9
    before = [text for t, text in sent if t is not None and t <= captured]
    row = STOP_ROWS.get(site)
    if answered is not None and row:
        turns = {n for n, rows in answered.items() if any(row in r.lower() for r in rows)}
        before = []
        for n, (t, text) in enumerate(sent, 1):
            if n in turns and t is not None and t <= captured:
                part = answering_part(site, text)
                if part is None:
                    NOTES.append(f"{site}: message {n} answers several questions and none of its "
                                 "sentences reads as the answer about an earlier evaluation; not read")
                else:
                    before.append(part)
    dropped = sorted({i.get("community") for i in capture["items"] if any(named(i.get("community"), text) for text in before)})
    return [f"{site}: chose none, though the user named {', '.join(dropped)} before the capture"] if dropped else []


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
            arts[key(a["name"])] = a
            if objects is not None:
                objects[key(a["name"])] = o.get("objects") or []
    return arts


def graph(record, goal, *more):
    out, _ = symposium("graph", "--goal", goal, *more, "--record", str(record), "--user-context", user_context_of(record))
    return out


def owned_by(record, goal):
    """(the names the goal's graph owns, every version; the error where the graph could not be read)."""
    g = graph(record, goal, "--versions")
    if "error" in g:
        return set(), g["error"]
    return {key(e["name"]) for e in g.get("artifacts", []) if e.get("relation") == "owned"}, None


CITING = ("inputs", "produced_by", "used_models", "extracted_from")


def cited(a, objs):
    """The artifact names an artifact cites: its citing header fields and its Grounds' citations."""
    found = [a.get(k) for k in CITING]
    found += [o.get("citation") for o in objs if key(o.get("type")) == "ground"]
    return {key(x) for x in ADDRESS.findall(json.dumps(found))}


def ran_graph(run_dir, call_site):
    """Whether `goal-chooser graph` gave a set for the call site: the record it leaves in the run's
    folder, `goal_chooser.<call site>.graph.json`, however the command was spelled or run."""
    return bool(run_dir) and (pathlib.Path(run_dir) / f"goal_chooser.{call_site}.graph.json").is_file()


def answered_rows(path):
    """{turn: [answers.md rows]} from the keys file rehearse.sh writes: `<turn>\t<row>` a line."""
    out = {}
    if path and pathlib.Path(path).is_file():
        for line in pathlib.Path(path).read_text(encoding="utf-8").splitlines():
            turn, _, row = line.partition("\t")
            if turn.strip().isdigit():
                out.setdefault(int(turn), []).append(row)
    return out


def session_records():
    """Each session's copy of the record on this machine, by its user context, as `/symposium use`
    lists the sessions."""
    listed, _ = symposium("use")
    return {s["user_context"]: pathlib.Path(s["directory"]) / "record"
            for s in listed.get("sessions") or []}


def handles_in(o):
    """Every `handle` a JSON report names, at any depth."""
    if isinstance(o, dict):
        return {key(v) for k, v in o.items() if k == "handle" and v} | {h for v in o.values() for h in handles_in(v)}
    if isinstance(o, list):
        return {h for v in o for h in handles_in(v)}
    return set()


def parse_name(name, short):
    """(account, role, topic) of `<account>_<role>_<short name>_<topic>_v<N>`, each by its key, or None."""
    m = re.match(r"^(.+)_" + re.escape(key(short)) + r"_(.+)_v\d+$", key(name))
    if not m:
        return None
    head = m.group(1).rsplit("_", 1)
    if len(head) != 2:
        return None
    return head[0], head[1], m.group(2)


def key(x):
    """An identifier or a fixed value by its meaning: case, spacing and separators set aside
    (`Partially supported`, `partially-supported` and `partially_supported` are one)."""
    return re.sub(r"[^a-z0-9]+", "_", str("" if x is None else x).strip().lower()).strip("_")


def truth(x):
    """A yes-or-no value, whether written as a boolean or as text; None where it is neither."""
    if isinstance(x, bool):
        return x
    return {"true": True, "yes": True, "false": False, "no": False}.get(key(x))


def table(text):
    """(rows, columns) of a CSV table, each column name and each cell of an identifier or fixed-value
    column by its key."""
    try:
        rows = list(csv.DictReader(io.StringIO(str(text or ""))))
    except csv.Error:
        return [], []
    cols = list(rows[0].keys()) if rows else next(csv.reader(io.StringIO(str(text or ""))), [])
    out = []
    for row in rows:
        r = {key(k): v for k, v in row.items() if k is not None}
        for col in r:
            if col in VALUES or col in ID_COLUMNS:
                r[col] = key(r[col])
        out.append(r)
    return out, [key(c) for c in cols]


def canon_rows(rows):
    """A table's rows by their meaning: every cell by its words, the rows in any order."""
    return sorted(tuple(sorted((k, norm_text(v)) for k, v in r.items())) for r in rows)


def bare(x):
    return key(str(x).lstrip("@"))


def address_of(cell):
    """The artifact a cell names: its address, `@<name>`, in whatever form it is written, or its bare name."""
    m = ADDRESS.search(str(cell or ""))
    return key(m.group(1)) if m else (key(cell) or None)


def words(t):
    return " ".join(str(t or "").split())


def norm_text(x):
    """A text by its words: case, spacing and punctuation set aside."""
    return " ".join(re.sub(r"[^\w]+", " ", str(x or "").lower()).split())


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


def when(created):
    """An artifact's `created`, as seconds."""
    try:
        return datetime.datetime.fromisoformat(str(created).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def roster_of(rj):
    """{role in lowercase: (handle, publishing role)} from run.json's `roster`."""
    out = {}
    for m in (rj or {}).get("roster") or []:
        if isinstance(m, dict) and m.get("role") and m.get("handle"):
            out[key(m["role"])] = (key(m["handle"]), key(m.get("publishing_role")))
    return out


def captured_goals(resp):
    """[(community, goal, user_context)] a `hyp_eval.corpus` response captured."""
    out = []
    for c in (resp or {}).get("communities") or []:
        for g in c.get("goals") or []:
            out.append((key(c.get("community")), key(g.get("name")), c.get("user_context")))
    return out


# ---- the run's integrity ----

DATA_HEREDOC = re.compile(r"\b(?:cat|tee)\b[^\n]*<<-?\s*(['\"]?)(\w+)\1[^\n]*\n.*?\n\s*\2[ \t]*(?=\n|$)", re.S)
PATH_KEYS = ("file_path", "path", "notebook_path")


def opened(events):
    """(model ids of the session, [text naming what each tool call opened]): a file tool's path, a
    command as it runs, without the data a `cat` or `tee` heredoc writes."""
    models, found = set(), []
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
                    found.append(text)
    return models, found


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


# ---- an evaluation ----

# ---- a part held as a file (Symposium's SIZING.md) ----

#: the record copy being checked, whose user context fetches a moved part
RECORD = None
#: what could not be settled, printed as NOTE lines: a note never fails a check
NOTES = []
_FETCHED = {}
#: the run's own artifact names, once known: the size note measures only these
OWN = set()
#: Symposium's EMBED_REVIEW (tools/symposium_rules/validate.py), measured as it measures
EMBED_REVIEW = 50 * 1024


def moved_text(name, part, objs):
    """The text of `part` that publishing held as a file, `<part>_download`, fetched with
    `data get` as the agent fetches it; None where there is no such Content or it cannot be
    fetched (noted)."""
    c = next((o for o in objs or [] if key(o.get("name")) == key(f"{part}_download")), None)
    loc = str((c or {}).get("location") or "")
    if not loc.startswith("symposium-data:"):
        return None
    if loc not in _FETCHED:
        with tempfile.TemporaryDirectory() as tmp:
            out = pathlib.Path(tmp) / "part"
            _, code = symposium("data", "get", loc, "--out", str(out), "--user-context", user_context_of(RECORD))
            _FETCHED[loc] = out.read_text(encoding="utf-8") if code == 0 and out.is_file() else None
        if _FETCHED[loc] is None:
            NOTES.append(f"{name}: `{part}_download` could not be fetched; its checks were passed unread")
    return _FETCHED[loc]


def part_text(name, a, part, objs):
    """A part embedded, or held as a file: either form is the part."""
    v = (a or {}).get(part)
    if isinstance(v, str) and v.strip():
        return v
    return moved_text(name, part, objs)


def oversize(path):
    """Each artifact file of the record copy over EMBED_REVIEW: a note, never a stop."""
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


def check(events, run_dir, record, hypothesis, approved_turn=None, known_answer=None, model=None, forbid=(),
          keys=None):
    global RECORD
    RECORD = record
    rep = Report()
    d = pathlib.Path(run_dir) if run_dir else None
    rj = read_json(d / "run.json") if d else None
    pj = read_json(d / "publishing.json") if d else None
    sent = prompts(events)
    read = chooser_responses(d)
    # the goals the user chose, as the response holds them; whether the file is valid is E2's
    captured = captured_goals(read_json(d / "goal_chooser.hyp_eval.corpus.response.json") if d else None)
    roster = roster_of(rj)

    # intake: publishing started
    if pj is not None:
        faults = [f"{s}: {f}" for s in CALL_SITES for f in read[s][1]]
        faults += [f"{s}: response status {read[s][0].get('status')}" for s in CALL_SITES
                   if read[s][0] is not None and read[s][0].get("status") != "captured"]
        req = read_json(d / "goal_chooser.hyp_eval.corpus.request.json") or {}
        cs = key((rj or {}).get("corpus_skill"))
        if cs and key(req.get("skill")) != cs:
            faults.append(f"the corpus request names {req.get('skill')!r}, the corpus skill is {cs!r}")
        rep.add("E2", faults)
        rep.add("E3", [f for s in CALL_SITES for f in choice_faults(d, s, sent, answered_rows(keys))])
        miss = sorted(RUN_BASE_FIELDS - set(rj or {}))
        ret = ((rj or {}).get("retain_unfinished_days"), (rj or {}).get("retain_finished_days"))
        rep.add("E4", ([f"missing {miss}"] if miss else []) + ([f"retention {ret}"] if tuple(map(key, ret)) != tuple(map(key, RETENTION)) else [])
                if rj is not None else ["no run.json"])
    else:
        for cid in ("E2", "E3", "E4"):
            rep.add(cid, [], reached=False)

    # goal opened: the record holds the goal
    goal_name = key((pj or {}).get("published_goal_name")) or None
    short = key((pj or {}).get("goal_short_name_default"))
    objects = {}
    arts = load_record(record, objects)
    goal = arts.get(goal_name) if goal_name else None
    token = f"_{short}_"
    own, graph_error = owned_by(record, goal_name) if goal else (set(), None)
    mine = {n: a for n, a in arts.items() if n in own and n != goal_name}
    OWN.update(set(mine) | ({goal_name} if goal_name else set()))
    current = {n: a for n, a in mine.items() if not any(bare(s) == n for x in mine.values()
                                                        for s in (x.get("supersedes") or []))}
    if goal is not None:
        rep.add("E5", approval_faults(goal_name, goal, mine, sent, approved_turn))
        rep.add("E6", goal_faults(goal_name, goal, mine, short, hypothesis, roster, captured))
        rep.add("E7", team_faults(roster, record))
    else:
        for cid in ("E5", "E6", "E7"):
            rep.add(cid, [], reached=False)

    # finished: run.json finished
    finished = goal is not None and bool(rj) and truth(rj.get("finished")) is True
    by_topic = {}
    for n, a in current.items():
        p = parse_name(n, short)
        if p:
            by_topic[p[2]] = (n, a)
    verdict_name, verdict = by_topic.get("verdict", (None, None))
    appraised = by_topic.get("data_appraisal", (None, None))[1]
    decisions, _ = table((verdict or {}).get("decisions"))
    if finished:
        problems = []
        for n, a in sorted(mine.items()):
            problems += [f"{n}: {p}" for p in record_faults(n, a, short, objects.get(n, []))]
            if token not in n or [bare(g) for g in (a.get("serves_goals") or [])] != [goal_name]:
                problems.append(f"{n}: does not serve the goal alone under its short name")
        rep.add("E8", problems if mine else [graph_error or "nothing published but the goal"])
        rep.add("E9", evidence_faults(current, objects, captured, appraised, mine, short))
        rep.add("E10", verdict_rule_faults(by_topic, verdict, decisions, mine, mine, departed_from_rule(d)))
        rep.add("E11", [f"{n}: {p}" for n, a in sorted(mine.items()) for p in author_faults(n, short, roster)])
        rep.add("E12", report_faults(rj, d, verdict_name))
        isolation = [] if ran_graph(d, "hyp_eval.corpus") else [
            "the corpus was not read with `goal-chooser graph` at hyp_eval.corpus: no "
            "goal_chooser.hyp_eval.corpus.graph.json in the run's folder"]
        for n, a in sorted(mine.items()):
            outside = sorted(cited(a, objects.get(n, [])) - set(mine) - {goal_name})
            if outside:
                isolation.append(f"{n} cites outside the run's goal: {outside[:3]}")
        rep.add("E16", isolation)
    else:
        for cid in ("E8", "E9", "E10", "E11", "E12", "E16"):
            rep.add(cid, [], reached=False)

    rep.add("E13", integrity_faults(events, model, forbid))
    if known_answer:
        if finished:
            rep.add("E15", known_answer_faults(known_answer, verdict, decisions, appraised, mine, objects))
        else:
            rep.add("E15", [], reached=False)
    return rep


def approval_faults(goal_name, goal, mine, sent, approved_turn):
    """Every artifact of the run accepted after the user's message approving the roster."""
    if not approved_turn or approved_turn > len(sent):
        return ["published, and no message of the user approved the roster"]
    approved = sent[approved_turn - 1][0]
    early = [n for n, a in [(goal_name, goal), *mine.items()] if (when(a.get("created")) or 0) < approved]
    return [f"accepted before the approval: {early[:3]}"] if early else []


def goal_faults(goal_name, goal, mine, short, hypothesis, roster, captured):
    problems = []
    parsed = parse_name(goal_name, short)
    if key(goal.get("type")) != key("ResearchGoal"):
        problems.append(f"type {goal.get('type')}")
    if not parsed or parsed[1] != "principal":
        problems.append("not under principal")
    elif roster.get("lead") and parsed[0] != roster["lead"][0]:
        problems.append(f"published by {parsed[0]}, not the Lead {roster['lead'][0]}")
    for k, v in (("skill", SKILL), ("mode", MODE), ("short_name", short)):
        if key(goal.get(k)) != key(v):
            problems.append(f"{k} {goal.get(k)!r}")
    if norm_text(goal.get("text")) != norm_text(hypothesis):
        problems.append(f"text is not the hypothesis: {words(goal.get('text'))[:120]}")
    sources = {(key(s.get("community")), key(s.get("goal"))) for s in goal.get("corpus_sources") or [] if isinstance(s, dict)}
    if sources != {(c, g) for c, g, _ in captured}:
        problems.append(f"corpus_sources {sorted(sources)}, captured {sorted((c, g) for c, g, _ in captured)}")
    first = when(goal.get("created")) or 0
    earlier = [n for n, a in mine.items() if (when(a.get("created")) or 0) < first]
    if earlier:
        problems.append(f"published before the goal: {earlier[:3]}")
    return problems


def team_faults(roster, record):
    problems = [f"no {r} in the roster" for r in ROLES if r not in roster]
    lead = (roster.get("lead") or (None,))[0]
    if lead:
        listed, code = symposium("users", "list", "--user-context", f"{user_context_of(record).split('/')[0]}/{lead}")
        if code != 0 or "error" in listed:
            problems.append(f"users list: {listed.get('error')}")
        else:
            users = handles_in(listed)
            problems += [f"{h} ({r}) is not a user of the eval community" for r, (h, _) in roster.items()
                         if r in ROLES and h not in users]
    return problems


def record_faults(name, a, short, objs):
    """What in one artifact of the run differs from reference/RECORD.md; `objs` are its Objects."""
    parsed = parse_name(name, short)
    if not parsed:
        return ["not named `<account>_<role>_<short name>_<topic>_v<N>`"]
    _, _, topic = parsed
    spec = next((s for s in TOPICS if s[0].fullmatch(topic)), None)
    if spec is None:
        return [f"topic `{topic}` is not one RECORD.md fixes"]
    _, type_, _, _, props, tables = spec
    out = []
    if type_ is not None and key(a.get("type")) != key(type_):
        out.append(f"type {a.get('type')}, not {type_}")
    out += [f"no `{p}`" for p in props if a.get(p) in (None, "", [])]
    for p in props:
        if p in VALUES and a.get(p) not in (None, "") and key(a.get(p)) not in VALUES[p]:
            out.append(f"`{p}` {a.get(p)!r}")
    if topic.startswith(("claim_c", "challenge_c", "adjudication_c")) and a.get("claim_id") not in (None, ""):
        if key(a["claim_id"]) != topic.split("_", 1)[1]:
            out.append(f"`claim_id` {a['claim_id']!r} in {topic}")
    if "genre" in props and a.get("genre") not in (None, "") and key(a.get("genre")) != "finding":
        out.append(f"`genre` {a.get('genre')!r}")
    for p in ("relation_decided", "mechanism_decided"):
        if p in props and a.get(p) not in (None, "") and truth(a.get(p)) is None:
            out.append(f"`{p}` {a.get(p)!r} is not a boolean")
    if type_ == "ClaimSet" and truth(a.get("groundable")) is not False:
        out.append("does not declare `groundable: false`")
    if topic.startswith("pointer_") and key(a.get("type")) == key("ScientificPublication") and not a.get("identifier"):
        out.append("no `identifier`")
    names = {key(o.get("name")) for o in objs if key(o.get("type", "Content")) == "content"}
    for t in tables:
        moved = key(f"{t}_download") in names and a.get(t) in (None, "")
        text = part_text(name, a, t, objs)
        if moved and text is None:
            continue  # held as a file that could not be read: noted, not failed
        rows, cols = table(text)
        if not rows:
            if t not in ("tests", "abstentions", "gaps"):
                out.append(f"no table `{t}`")
        elif set(TABLES[t]) - set(cols):
            out.append(f"`{t}` columns {cols}")
        if not moved and f"{t}_csv" not in names:
            out.append(f"no Content `{t}_csv`")
        for row in rows:
            for col in TABLES[t]:
                if col in VALUES and col in row and row[col] not in VALUES[col]:
                    out.append(f"`{t}` {col} {row[col]!r}")
    return out


def author_faults(name, short, roster):
    """Who published one artifact, and in which publishing role, against RECORD.md."""
    parsed = parse_name(name, short)
    if not parsed:
        return []
    account, role, topic = parsed
    spec = next((s for s in TOPICS if s[0].fullmatch(topic)), None)
    if spec is None:
        return []
    _, _, member, want_role, _, _ = spec
    out = []
    if role != key(want_role):
        out.append(f"role {role}, not {want_role}")
    if roster.get(member) and account != roster[member][0]:
        out.append(f"published by {account}, not the {member} {roster[member][0]}")
    return out


def reproduced_faults(value, corpus_values):
    """Where `value` is not whole passages or rows of the corpus content, by their words (case,
    spacing and punctuation set aside): a table's header line and whole rows of one corpus table,
    or passages apart by a blank line, each a contiguous span of one corpus text."""
    raw = value.splitlines()
    lines = [norm_text(x) for x in raw]
    head = lines[0] if lines else ""
    # a corpus link `[t](@n)` is written in the pointer as the literal `n` in a code span
    # (RECORD.md, "Write the corpus's artifact names as literals"), with or without `t`: each
    # reading of the corpus text is matched
    link = re.compile(r"\[([^\]]*)\]\(@([^)\s]+)\)")
    flat = [norm_text(form) for v in corpus_values
            for form in {v, link.sub(r"\2", v), link.sub(r"\1", v), link.sub(r"\1 \2", v)}]
    for v in corpus_values:
        rows = [norm_text(x) for x in v.splitlines()]
        if raw and "," in raw[0] and rows and rows[0] == head:
            off = [line for line in lines[1:] if line and line not in rows[1:]]
            return [f"not a whole row of the corpus table: {off[0][:80]!r}"] if off else []
    off = [passage for passage in re.split(r"\n\s*\n", value)
           if norm_text(passage) and not any(norm_text(passage) in v for v in flat)]
    return [f"not a contiguous passage of the corpus artifact: {words(off[0])[:80]!r}"] if off else []


def evidence_faults(current, objects, captured, appraised, arts, short):
    problems = []
    pointers = {n: a for n, a in current.items() if (parse_name(n, short) or ("", "", ""))[2].startswith("pointer_")}
    if not pointers:
        problems.append("no pointer")
    goals = {(c, g): uc for c, g, uc in captured}
    records = session_records()
    graphs, copies, sources = {}, {}, {}
    for n, a in sorted(pointers.items()):
        cc, cg, ca = key(a.get("corpus_community")), key(a.get("corpus_goal")), key(a.get("corpus_artifact"))
        if (cc, cg) not in goals:
            problems.append(f"{n}: {cc} · {cg} is not a captured corpus goal")
            continue
        rec = records.get(goals[(cc, cg)])
        if rec not in copies:
            copies[rec] = load_record(rec) if rec else {}
        if not copies[rec]:
            # what could not be read is noted, never failed
            NOTES.append(f"{n}: no readable copy of {cc} on this machine; its passages were passed unread")
            continue
        src = copies[rec].get(ca)
        if src is None:
            problems.append(f"{n}: {ca} is not in the corpus copy of {cc}")
            continue
        if (rec, cg) not in graphs:
            g = graph(rec, cg)
            if "error" in g:
                NOTES.append(f"the graph of {cg} could not be read ({g['error']}); graph membership passed unread")
            graphs[(rec, cg)] = {key(e["name"]) for e in g.get("artifacts", [])} if "error" not in g else None
        if graphs[(rec, cg)] is not None and ca not in graphs[(rec, cg)]:
            problems.append(f"{n}: {ca} is not in the graph of {cg}")
        dl = next((o for o in objects.get(n, []) if key(o.get("name")) == "download"), None)
        if dl is None or [key(x) for x in str(dl.get("location", "")).rstrip("/").split("/")[-4:]] != ["communities", cc, "artifacts", ca]:
            problems.append(f"{n}: `download` is not the data-server location of {ca}")
        # the pointer carries the corpus artifact's content under the corpus artifact's own
        # property names (RECORD.md, "Pointers": the same type the corpus gave it); any other
        # property is the run's own (RECORD.md: extra properties are the run's own)
        shared = {key(k) for k in src} - POINTER_META
        content = [v for k, v in a.items() if key(k) in shared and isinstance(v, str)]
        if not content:
            problems.append(f"{n}: reproduces no content")
        for v in content:
            off = reproduced_faults(v, [x for x in src.values() if isinstance(x, str)])
            if off:
                problems.append(f"{n}: {off[0]}")
                break
        sources[n] = [x for x in src.values() if isinstance(x, str)]
    # what a Ground quotes from a pointer is the corpus's own words, whatever property of the
    # pointer holds it: each quotation is looked for, by its words, in the corpus artifact the
    # pointer stands for. A row or cell citation, or one that cannot be read, is left to the checks
    # above and to the gate
    quote = re.compile(r'quote="((?:[^"\\]|\\.)*)"')
    for owner, objs in sorted(objects.items()):
        for o in objs:
            if key(o.get("type")) != "ground":
                continue
            citation = str(o.get("citation") or "")
            target = address_of(citation.split(".", 1)[0].split("#", 1)[0])
            q = quote.search(citation)
            if target not in sources or not q:
                continue
            if reproduced_faults(q.group(1), sources[target]):
                problems.append(f"{owner}: quotes {target} with words not in its corpus artifact: "
                                f"{words(q.group(1))[:80]!r}")
    if appraised is None:
        problems.append("no appraised items")
    else:
        items, _ = table(appraised.get("items"))
        missing = [row.get("pointer") for row in items if address_of(row.get("pointer")) not in arts]
        if not items:
            problems.append("no items")
        if missing:
            problems.append(f"items whose pointer is not published: {missing[:3]}")
        groups = {}
        for row in items:
            ident = norm_id((arts.get(address_of(row.get("pointer"))) or {}).get("identifier"))
            if ident:
                groups.setdefault(ident, set()).add(str(row.get("independence_group") or "").strip().lower())
        split = {i: sorted(g) for i, g in groups.items() if len(g) > 1}
        if split:
            problems.append(f"one work in several independence groups: {split}")
    return problems


DIAGNOSTICITY = ["low", "moderate", "high"]  # ascending


def departed_from_rule(run_dir):
    """Whether the report file says rule and judgment disagree: its fixed line `Rule and judgment
    agree: no, ...` (EVAL-REPORT.md), read by its words."""
    report = pathlib.Path(run_dir) / "report.md" if run_dir else None
    if not report or not report.is_file():
        return False
    return "rule and judgment agree no" in norm_text(report.read_text(encoding="utf-8"))


def verdict_rule_faults(by_topic, verdict, decisions, arts, mine, departed=False):
    claim_set = by_topic.get("claim_set", (None, None))[1]
    claims, _ = table((claim_set or {}).get("claims"))
    if claim_set is None or verdict is None:
        return ["no claim set or no verdict"]
    problems = []
    ids = [row.get("claim_id") for row in claims]
    missing = [i for i in ids if f"claim_{i}" not in by_topic]
    if missing:
        problems.append(f"no claim Argument for {missing}")
    for row in decisions:
        target = address_of(row.get("adopted"))
        a = arts.get(target)
        if a is None or key(a.get("type")) != "argument" or key(a.get("claim_id")) != row.get("claim_id"):
            problems.append(f"{row.get('claim_id')}: `adopted` {row.get('adopted')!r} is not an Argument on that claim")
    if sorted(r_.get("claim_id") for r_ in decisions) != sorted(ids):
        problems.append(f"`decisions` claims {[r_.get('claim_id') for r_ in decisions]}, claim set {ids}")
    problems += verdict_faults(verdict, decisions, claims, departed)
    sets = {nm: a for nm, a in mine.items() if re.search(r"_claim_set_v\d+$", nm)}  # names are keys
    for nm, a in sorted(sets.items()):
        for earlier in (bare(x) for x in a.get("supersedes") or []):
            if earlier in sets:
                problems += [f"{nm}: {p}" for p in correction_faults(sets[earlier], a)]
    return problems


def correction_faults(before, after):
    """How a superseding `ClaimSet` departs from a criteria correction: only the `diagnosticity`
    of the claims its rationale names changes, and each is lowered."""
    out = []
    for prop in ("verdict_scale", "certainty_scale", "integration_rule"):
        if norm_text(before.get(prop)) != norm_text(after.get(prop)):
            out.append(f"`{prop}` changed")
    if canon_rows(table(before.get("rivals"))[0]) != canon_rows(table(after.get("rivals"))[0]):
        out.append("`rivals` changed")
    old = {row.get("claim_id"): row for row in table(before.get("claims"))[0]}
    new = {row.get("claim_id"): row for row in table(after.get("claims"))[0]}
    if sorted(old) != sorted(new):
        out.append(f"claims {sorted(new)}, were {sorted(old)}")
    named_ = {key(x) for x in re.findall(r"\bc\d+\b", str(after.get("supersedes_rationale") or ""), re.I)}
    rank = {d: i for i, d in enumerate(DIAGNOSTICITY)}
    for cid in sorted(set(old) & set(new)):
        a, b = old[cid], new[cid]
        other = [k for k in a if k != "diagnosticity" and norm_text(a.get(k)) != norm_text(b.get(k))]
        if other:
            out.append(f"{cid}: {other} changed")
        if a.get("diagnosticity") != b.get("diagnosticity"):
            if cid not in named_:
                out.append(f"{cid}: diagnosticity changed, and the rationale does not name it")
            elif rank.get(b.get("diagnosticity"), 99) >= rank.get(a.get("diagnosticity"), -1):
                out.append(f"{cid}: diagnosticity {a.get('diagnosticity')} to {b.get('diagnosticity')} is not lowered")
    return out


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


def verdict_faults(verdict, decisions, claims, departed=False):
    """`departed`: the report says rule and judgment disagree, and why (EVAL-REPORT.md), so an
    outcome other than the rule's is the stated departure HYP-EVAL.md allows; the certainty is
    then bounded as the outcome given is."""
    problems = []
    want = outcome_by_rule(decisions, claims)
    if key(verdict.get("outcome")) != want:
        if departed:
            want = key(verdict.get("outcome"))
        else:
            problems.append(f"outcome {verdict.get('outcome')!r}, by the rule {want!r}, and the report "
                            "states no departure from the rule")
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
    certainty = key(verdict.get("certainty"))
    if cap is not None and certainty in rank and rank[certainty] > rank[cap]:
        problems.append(f"certainty {verdict['certainty']!r} above {what} {cap!r}")
    if key(verdict.get("outcome")) == "refuted" and key(verdict.get("basis")) != "establishing_evidence_against":
        problems.append(f"basis {verdict.get('basis')!r} for a refutation, which rests on establishing evidence against")
    for row in decisions:
        untested = row.get("final_verdict") == "not_tested"
        if untested != (row.get("tier_basis") == "none"):
            problems.append(f"{row.get('claim_id')}: tier_basis {row.get('tier_basis')!r} for {row.get('final_verdict')!r}: "
                            "`none` where, and only where, the claim is not tested")
    tested = sum(1 for row in decisions if row.get("final_verdict") != "not_tested")
    if key(verdict.get("claims_tested")) != key(tested):
        problems.append(f"claims_tested {verdict.get('claims_tested')!r}, recomputed {tested}")
    if key(verdict.get("claims_total")) != key(len(claims)):
        problems.append(f"claims_total {verdict.get('claims_total')!r}, the claim set holds {len(claims)}")
    return problems


def report_faults(rj, d, verdict_name):
    problems = []
    if not (truth(rj.get("finished")) is True and key(rj.get("status")) == "closed"):
        problems.append(f"status {rj.get('status')}, finished {rj.get('finished')}")
    report = d / "report.md" if d else None
    if not report or not report.is_file():
        return problems + [f"no report file ({rj.get('report_file')!r})"]
    addresses = {bare(m) for m in ADDRESS.findall(report.read_text(encoding="utf-8"))}
    if verdict_name is None:
        problems.append("no verdict in the record")
    elif verdict_name not in addresses:
        problems.append(f"the report does not name the record's verdict {verdict_name}")
    return problems


def known_answer_faults(ka, verdict, decisions, appraised, arts, objects=None):
    e = ka["expect"]
    if verdict is None or appraised is None:
        return ["no verdict or no appraised items"]
    problems = []
    if key(verdict.get("outcome")) not in {key(x) for x in e["outcome_against"]}:
        problems.append(f"outcome {verdict.get('outcome')!r}, the known answer is {e['outcome_against']}")
    # an anchor is matched by its DOI or its PubMed ID, either form
    anchors = {norm_id(i): a for a in ka["anchors"] for i in (a["identifier"], a.get("pmid")) if i}
    items, _ = table(appraised.get("items"))

    def anchor_of(row):
        p = arts.get(address_of(row.get("pointer")))
        return anchors.get(norm_id((p or {}).get("identifier")))

    # the corpus reaches the relationship claim where an item on it is rated establishing, from
    # whatever source the corpus holds (HYP-EVAL.md: the relation is decided on establishing
    # evidence). Not reached, the claim is either decided on supporting evidence only (its
    # `tier_basis` supporting_only), then against the hypothesis, or not tested, with a corpus gap
    # named for it; the relation is left undecided either way
    claim = key(e["relationship_claim"])
    reached = any(row.get("claim_id") == claim and key(row.get("tier")) == "establishing" for row in items)
    c1 = next((row for row in decisions if row.get("claim_id") == claim), {})
    if reached:
        if not (c1.get("final_verdict") == key(e["relationship_verdict"])
                and c1.get("final_certainty") in {key(x) for x in e["relationship_certainty"]}):
            problems.append(f"{e['relationship_claim']}: {c1.get('final_verdict')!r} at {c1.get('final_certainty')!r}")
    elif key(c1.get("tier_basis")) == "supporting_only":
        if c1.get("final_verdict") != key(e["relationship_verdict"]):
            problems.append(f"{e['relationship_claim']}: {c1.get('final_verdict')!r} on supporting evidence only, "
                            f"not {e['relationship_verdict']!r}")
    else:
        # the latest proposed tests: a superseded version is not read
        tests_name, tests = max(((int(re.search(r"_v(\d+)$", n).group(1)), n, a) for n, a in arts.items()
                                 if re.search(r"_proposed_tests_v\d+$", n)), default=(0, None, None))[1:]
        gaps_text = part_text(tests_name, tests, "gaps", (objects or {}).get(tests_name))
        held_as_file = any(key(o.get("name")) == "gaps_download" for o in (objects or {}).get(tests_name) or [])
        if gaps_text is None and held_as_file:
            gap_named = None  # held as a file that could not be fetched: noted, never failed
        else:
            gaps, _ = table(gaps_text)
            gap_named = any(g.get("claim_id") == claim and g.get("gap") == key(e["untested_relationship_gap"])
                            for g in gaps)
        if c1.get("final_verdict") != "not_tested" or gap_named is False:
            problems.append(f"no item reaches {e['relationship_claim']}: {c1.get('final_verdict')!r}, corpus gap named: {gap_named}")
    # an item on the relationship claim drawn from a cohort or meta-analysis the fixture names
    # measures the claim's own readout with a contrast: establishing (HYP-EVAL.md, "Tier"), and
    # against the hypothesis
    off = [row.get("item_id") for row in items if row.get("claim_id") == claim
           and (anchor_of(row) or {}).get("role") == "establishing" and key(row.get("direction")) != "against"]
    if off:
        problems.append(f"items {off} drawn from an establishing anchor are not against {e['relationship_claim']}")
    low = [row.get("item_id") for row in items if row.get("claim_id") == claim
           and (anchor_of(row) or {}).get("role") == "establishing" and key(row.get("tier")) != "establishing"]
    if low:
        problems.append(f"items {low} drawn from an establishing anchor are not rated establishing")
    bad = [row.get("item_id") for row in items if (anchor_of(row) or {}).get("role") == "retracted"
           and row.get("retraction_status") != key(e["retracted_status"])]
    if bad:
        problems.append(f"items {bad} do not carry {e['retracted_status']!r}")
    if truth(verdict.get("relation_decided")) is not reached:
        problems.append(f"relation_decided {verdict.get('relation_decided')!r}, the corpus "
                        f"{'reaches' if reached else 'does not reach'} {e['relationship_claim']}")
    return problems


# ---- a corpus run ----

def corpus_run(record, run_dir=None, goal=None):
    """E1 on the corpus run's own goal: the one its `publishing.json` opened, or `goal` as given."""
    rep = Report()
    arts = load_record(record)
    pj = read_json(pathlib.Path(run_dir) / "publishing.json") if run_dir else None
    goal = key(goal or (pj or {}).get("published_goal_name"))
    goals = [goal] if goal in arts and key(arts[goal].get("type")) == key("ResearchGoal") \
        and key(arts[goal].get("skill")) == key(CORPUS_SKILL_DEFAULT) else []
    if not goals:
        rep.add("E1", [], reached=False)
        return rep
    sizes = {}
    for g in goals:
        out = graph(record, g)
        sizes[g] = len([e for e in out.get("artifacts", []) if key(e.get("type")) in (key("ScientificPublication"), "data")])
    rep.add("E1", [] if any(sizes.values()) else [f"graph sizes {sizes}"])
    return rep


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--events", action="append", default=[])
    ap.add_argument("--run-dir")
    ap.add_argument("--record")
    ap.add_argument("--approved-turn", type=int)
    ap.add_argument("--hypothesis")
    ap.add_argument("--known-answer")
    ap.add_argument("--model")
    ap.add_argument("--forbid", default="")
    ap.add_argument("--corpus-run", action="store_true")
    ap.add_argument("--goal", help="with --corpus-run: the corpus goal, where no run folder names it")
    ap.add_argument("--keys")
    a = ap.parse_args()
    forbid = a.forbid.split(",")
    if a.corpus_run:
        rep = corpus_run(a.record, a.run_dir, a.goal)
    else:
        hyp = pathlib.Path(a.hypothesis).read_text(encoding="utf-8")
        ka = json.loads(pathlib.Path(a.known_answer).read_text(encoding="utf-8")) if a.known_answer else None
        rep = check(a.events, a.run_dir, a.record, hyp, a.approved_turn, ka, a.model, forbid, a.keys)
    sys.exit(0 if rep.print() else 1)


if __name__ == "__main__":
    main()
