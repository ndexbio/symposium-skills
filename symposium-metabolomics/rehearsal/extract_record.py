#!/usr/bin/env python3
"""Extract the facts the rehearsal's assertions read from a run of THIS skill.

    extract_record.py --library <record dir> [--interpretation <record dir>]
                      [--files <dir>] [--run-dir <run files> ...] [--closing <reply.md>]
                      [--approved <flag file> ...]
                      [--short-name <name>] [--interpretation-short-name <name>]
                      [--events <turnNN.jsonl> ...] [--events-interpret <turnNN.jsonl> ...]
                      --out facts.json [--per-feature out.csv]

`<record dir>` is a member's synced copy of a community's record: one JSON file per artifact.
`--files` holds the files the record cites, fetched beforehand, each saved as
`<artifact name>.<content name>` with any extension. `--run-dir` is a mode's run folder files
(run.json, the report PDF), `--closing` the analyze session's last message, and
`--approved` the flag file the driver writes when the user approves publishing (its time is the
approval's), each given in the order analyze, interpret. `--short-name` names the analysis goal
and `--interpretation-short-name` the interpretation goal, by `short_name`: each community holds
earlier runs' goals too. `--events` are the analyze session's event streams, and
`--events-interpret` the interpret session's: each `goal-chooser graph` call site the session
ran is read from them.

Which artifacts belong to a goal is Symposium's to say: Symposium's own commands, run as the
agent runs them, compute every graph, goal listing and one-goal check this reads (`goals`,
`graph`, `check-goal`, each with `--record <record dir>` and the `--user-context` the record
copy belongs to), so the checks apply the rules the skill applies. `SYMPOSIUM` names the Symposium command (default:
the machine-wide skill's `main.py`). A record dir is a member's copy,
`~/.symposium/member/<community>/<handle>/record`, so its path names the user context it is read
as.

A record names and shapes its tables as the member who published them chose, so tables are
found by what their title and description say, and reduced to the values an assertion compares.
What cannot be found is recorded as absent, never guessed. After a change to how the skill
describes its tables, check the `absent` line this prints before reading the comparison.

Needs only the standard library.
"""

import argparse
import csv
import datetime
import gzip
import io
import json
import os
import pathlib
import re
import shlex
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import extract_local as L  # noqa: E402  (the reducers are shared with the gold extractor)

csv.field_size_limit(sys.maxsize)
HEX64 = re.compile(r"\b[0-9a-f]{64}\b")


def load_record(d, short):
    out = []
    if not d:
        return out
    for p in sorted(pathlib.Path(d).glob("*.json")):
        try:
            o = json.loads(p.read_text(encoding="utf-8"))
        except ValueError:
            continue
        a = o.get("artifact") if isinstance(o, dict) else None
        if not a or not a.get("name"):
            continue  # not an artifact: the record folder holds other files too
        if short and short not in a["name"]:
            continue
        out.append(o)
    return out


SYMPOSIUM = shlex.split(os.environ.get("SYMPOSIUM")
                        or f"python3 {pathlib.Path.home()}/.claude/skills/symposium/scripts/main.py")
SKILL_NAME = "symposium-metabolomics"


def call(*argv):
    """One Symposium command -> (exit code, its JSON answer); a command that prints no JSON ends
    the extraction with what it printed."""
    try:
        out = subprocess.run([*SYMPOSIUM, *argv], capture_output=True, text=True)
    except OSError as e:
        sys.exit(f"Symposium did not run ({shlex.join(SYMPOSIUM)}): {e}; SYMPOSIUM names its command")
    try:
        return out.returncode, json.loads(out.stdout)
    except ValueError:
        sys.exit(f"Symposium did not answer ({shlex.join(SYMPOSIUM)} {argv[0]}): "
                 f"{(out.stderr or out.stdout).strip()[:300]}")


PATH = re.compile(r"(?:~|/)[^\s'\"(),;<>|]+\.[A-Za-z0-9]{2,5}\b")


def intake(run_dir):
    """What the run's working file records at intake: its mode, task, whether it holds the
    question and the analyses it draws on, and every file path it names, each with whether it is
    a full path and the file is there. None where no run.json was kept."""
    try:
        rj = json.loads((pathlib.Path(run_dir) / "run.json").read_text(encoding="utf-8")) if run_dir else None
    except (OSError, ValueError):
        rj = None
    if not isinstance(rj, dict):
        return None

    def strings(v):
        if isinstance(v, str):
            yield v
        elif isinstance(v, dict):
            for x in v.values():
                yield from strings(x)
        elif isinstance(v, list):
            for x in v:
                yield from strings(x)
    paths = sorted({p for s in strings(rj) for p in PATH.findall(s)})
    task = rj.get("task")
    return {"mode": rj.get("mode"), "task_id": task.get("id") if isinstance(task, dict) else None,
            "question": isinstance(rj.get("question"), str) and bool(rj["question"].strip()),
            "analysis_sources": bool(rj.get("analysis_sources")),
            "files": [{"path": p, "full": os.path.isabs(os.path.expanduser(p)),
                       "exists": pathlib.Path(os.path.expanduser(p)).is_file()} for p in paths]}


def user_context(record_dir):
    """The user context a record copy belongs to, from its path:
    `<community>/<handle>/record` -> `<community>/<handle>`."""
    d = pathlib.Path(record_dir).resolve()
    return f"{d.parent.parent.name}/{d.parent.name}"


def symposium(record_dir, *argv):
    """One of Symposium's goal commands on a record copy, as JSON."""
    _, res = call(*argv, "--record", str(record_dir), "--user-context", user_context(record_dir))
    if "error" in res:
        sys.exit(f"Symposium: {res['error']}")
    return res


def skill_goals(record_dir, mode):
    """This skill's goals of one mode in a record copy."""
    return [g["name"] for g in symposium(record_dir, "goals", "--where", f"skill={SKILL_NAME}",
                                         "--where", f"mode={mode}")["goals"]]


def graph_names(record_dir, goals, type_=None):
    """The names in the graph of the goals given, the goals included."""
    if not goals:
        return set()
    argv = ["graph"] + [x for g in goals for x in ("--goal", g)] + (["--type", type_] if type_ else [])
    return {e["name"] for e in symposium(record_dir, *argv)["artifacts"]
            if not type_ or e["relation"] != "goal"}


def graph_sites(run_dir):
    """The call sites `goal-chooser graph` gave a set for, from the records it leaves in the run's
    folder (`goal_chooser.<call site>.graph.json`), however the command was spelled or run. None
    where there is no run folder to read."""
    if not run_dir or not pathlib.Path(run_dir).is_dir():
        return None
    sites = set()
    for f in pathlib.Path(run_dir).glob("goal_chooser.*.graph.json"):
        try:
            rec = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            rec = {}
        m = re.match(r"goal_chooser\.(.+)\.graph\.json$", f.name)
        sites.add((rec.get("call_site") if isinstance(rec, dict) else None) or (m.group(1) if m else f.name))
    return sorted(sites)


def load_run_json(run_dir):
    try:
        rj = json.loads((pathlib.Path(run_dir) / "run.json").read_text(encoding="utf-8")) if run_dir else None
    except (OSError, ValueError):
        return None
    return rj if isinstance(rj, dict) else None


def captured_sites(run_dir):
    """The call sites whose goal-chooser response the run folder holds."""
    if not run_dir:
        return []
    return sorted({m.group(1) for f in pathlib.Path(run_dir).glob("goal_chooser.*.response.json")
                   for m in [re.match(r"goal_chooser\.(.+)\.response\.json$", f.name)] if m})


def outside_citations(arts, own):
    """[(artifact, name)] where an artifact cites, by a citing field or a Ground, an artifact
    outside `own`."""
    names = lambda v: {n.lstrip("@") for n in re.findall(r"@[A-Za-z0-9_\-]+", json.dumps(v))} if v else set()
    out = set()
    for o in arts:
        h = o["artifact"]
        cites = names(h.get("inputs")) | names(h.get("used_models")) | ground_citations(o)
        cites |= {str(h.get(k)).lstrip("@") for k in ("produced_by", "extracted_from") if h.get(k)}
        out |= {(h["name"], n) for n in cites - own}
    return sorted(out)


def ground_citations(o):
    """Artifact names a Ground of this artifact cites."""
    return {m for x in o.get("objects", []) if x.get("type") == "Ground"
            for m in re.findall(r"@([A-Za-z0-9_\-]+)", str(x.get("citation", "")))}


def analysis_of(record_dir, arts, short_name, goal):
    """The chosen analysis's graph: this skill's analyze goal named by --analysis-goal or
    --short-name, or the only one."""
    goals = skill_goals(record_dir, "analyze")
    headers = {o["artifact"]["name"]: o["artifact"] for o in arts}
    if goal:
        chosen = goal
    elif short_name:
        chosen = next((n for n in goals if headers[n].get("short_name") == short_name), None)
    else:
        chosen = goals[0] if len(goals) == 1 else None
    if not chosen:
        sys.exit(f"the library holds {len(goals)} analyses by this skill; name one with --short-name "
                 f"or --analysis-goal: {sorted(goals)}")
    keep = graph_names(record_dir, [chosen])
    return [o for o in arts if o["artifact"]["name"] in keep], chosen


def words(o):
    a = o["artifact"]
    return " ".join(str(a.get(k, "")) for k in ("name", "title", "description")).lower().replace("_", " ").replace("-", " ")


def contents(o):
    return [x for x in o.get("objects", []) if x.get("type") == "Content"]


def embedded_tables(o, prop=None):
    """Every CSV held in a string property of the artifact, as lists of row dicts; with `prop`,
    only the properties whose name holds it."""
    out = []
    for k, v in (o.get("artifact") or {}).items():
        if prop and prop not in k.lower():
            continue
        if isinstance(v, str) and "\n" in v and v.count(",") >= 2 and k not in ("description", "procedure", "text", "import_method", "rationale"):
            try:
                rows = list(csv.DictReader(io.StringIO(v)))
            except csv.Error:
                continue
            if rows and len(rows[0]) >= 2:
                out.append(rows)
    return out


def file_tables(o, files, content=None):
    out = []
    if not files:
        return out
    name = o["artifact"]["name"]
    for c in contents(o):
        if content is not None and c.get("name") != content:
            continue
        for p in pathlib.Path(files).glob(f"{name}.{c.get('name')}*"):
            if p.suffix.lower() in (".png", ".pdf", ".py", ".svg"):
                continue
            # a stored file carries no reliable name: recognise gzip by its magic bytes, and read
            # only what looks like a table (code and text are stored beside the tables too)
            with open(p, "rb") as raw:
                magic = raw.read(2)
            opener = gzip.open if magic == b"\x1f\x8b" else open
            try:
                with opener(p, "rt", encoding="utf-8-sig", newline="") as f:
                    head = f.read(4096)
                    first = head.split("\n", 1)[0]
                    if first.startswith(("#", '"""', "import ", "from ", "%PDF", "def ", "<")) or (
                        first.count(",") < 1 and first.count("\t") < 1
                    ):
                        continue
                    f.seek(0)
                    dialect = "excel-tab" if first.count("\t") > first.count(",") else "excel"
                    out.append(list(csv.DictReader(f, dialect=dialect)))
            except (OSError, csv.Error, UnicodeDecodeError, EOFError):
                continue
    return out


def find_table(arts, files, must, must_not=(), prefer_file=False, prop=None, content=None):
    """A table of the latest artifact whose name, title and description hold every word in
    `must` and none in `must_not`. One artifact often holds several tables, so `prop` narrows
    to an embedded property whose name holds it, and `content` to the file of one Content. Where
    neither is given, the largest table is taken."""
    hits = [o for o in arts if o["artifact"].get("type") == "Data" and all(w in words(o) for w in must)
            and not any(w in words(o) for w in must_not)]
    hits.sort(key=lambda o: str(o["artifact"].get("created") or ""))
    for o in reversed(hits):
        if prop is not None or content is not None:
            tabs = (embedded_tables(o, prop) if prop is not None else []) + (file_tables(o, files, content) if content is not None else [])
            if prop is not None and not tabs:
                # the property may have been held as a file when published (Symposium's
                # SIZING.md): read its `<property>_download` in its place
                for c in contents(o):
                    n = str(c.get("name", ""))
                    if n.endswith("_download") and prop in n.lower():
                        tabs += file_tables(o, files, n)
        elif prefer_file:
            tabs = file_tables(o, files) + embedded_tables(o)
        else:
            tabs = embedded_tables(o) + file_tables(o, files)
        if tabs:
            return max(tabs, key=len)
    return None


def keyed_first(table, value_cols=None, key=None):
    """A table keyed by the column RECORD.md names as its key (`key`, matched in canonical form),
    whatever the column order; by its first column only where it has no such column."""
    if not table:
        return None
    cols = list(table[0])
    named = [c for c in cols if key and L.canon(c) == L.canon(key)]
    return L.keyed(table, named[0] if named else cols[0], value_cols)


def added_back_count(filter_table):
    """The features the review added back, from the filter table's `added_back` column
    (RECORD.md); a table without it falls back to a rescue column."""
    c = L.col(filter_table[0], "added_back", "added back", "rescued")
    if not c:
        return None
    return sum(str(r[c]).strip().lower() in ("true", "1", "yes", "y") for r in filter_table)


def decision_key(k):
    """A decision-record key in canonical form: lowercase, letters and digits only, the -ise/-isation
    spellings read as -ize/-ization."""
    k = re.sub(r"is(ation|ations|e|ed|es|ing)\b", r"iz\1", str(k or "").lower())
    return re.sub(r"[^a-z0-9]", "", k)


def decision_block(procedure, section):
    """One block of a stage's decision record, as its Analysis's `procedure` states it (RECORD.md,
    "Stages": the stage's block of ANALYZE.md, "What Each Stage Records"): {key: value}, keys in
    canonical form. The block is the line `<section>:` and the indented `<key>: <value>` lines
    under it, read whatever the case, spelling, indentation or code fence; None where the
    procedure has no such block."""
    want, block = decision_key(section), None
    for line in str(procedure or "").splitlines():
        if line.strip().startswith("```"):
            continue
        m = re.match(r"^(\s*)([A-Za-z][\w -]*?)\s*:\s*(.*?)\s*(#.*)?$", line)
        if block is None:
            if m and not m.group(1) and decision_key(m.group(2)) == want and not m.group(3):
                block = {}
            continue
        if not line.strip():
            continue
        if not m or not m.group(1):
            break  # the next block, or prose
        block[decision_key(m.group(2))] = m.group(3)
    return block


# the accepted names of the per-feature results' columns, used to find the table and to read it:
# RECORD.md names the primary ones; the others are names runs have used for the same statistic
FC_COLS = (r"primary_log2_?fc", r"(baseline|base|b)_log2_?fc(_surg(ery)?_vs_none)?", r"log2_?fc")
Q_COLS = (r"primary_q", r"(baseline|base|b)_q(_filtered)?(_family)?", r"q(_value)?", r"p_?adj", r"fdr")
P_COLS = (r"primary_p", r"(baseline|base|b)_(raw_)?p(_raw)?", r"p(_raw|_value)?")
IB_COLS = (r"interaction_beta", r"(mm_)?int(eraction)?_b(eta)?")
IP_COLS = (r"interaction_p(_raw|_value)?", r"(mm_)?int(eraction)?_p(_raw)?")
IQ_COLS = (r"interaction_q(_filtered)?", r"(mm_)?int(eraction)?_q(_filtered)?")


def per_feature(table, out_csv):
    if not table:
        return None
    # a table that also carries removed features marks the primary family: the features
    # retained by the filters and those added back by the review; keep those
    marks = [k for k in table[0] if k.strip().lower() in ("retained", "added_back", "in_primary_family", "primary_family")]
    if marks and len(table) > 1:
        kept = [r for r in table if any(str(r[k]).strip().lower() in ("true", "1", "yes", "y") for k in marks)]
        table = kept or table
    r0 = table[0]

    def exact(*patterns):
        """The first column whose whole name matches one of the patterns, in their order: a
        table may carry the same statistic for several contrasts, and the primary one is the
        one named plainly."""
        for pat in patterns:
            for k in r0:
                if re.fullmatch(pat, k.strip().lower()):
                    return k
        return None

    c_id = exact(r"row[ _]?id", r"feature[ _]?id", r"id") or L.col(r0, "row id", "feature") or next(iter(r0))
    c_fc = exact(*FC_COLS) or L.col(r0, "baseline log2fc")
    c_q = exact(*Q_COLS) or L.col(r0, "baseline q")
    c_p = exact(*P_COLS) or L.col(r0, "baseline p")
    c_ib = exact(*IB_COLS)
    c_ip = exact(*IP_COLS)
    c_iq = exact(*IQ_COLS)
    keep = [(r[c_id], r.get(c_fc, ""), r.get(c_p, "") if c_p else "", r.get(c_q, "")) for r in table]
    if out_csv:
        with open(out_csv, "w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(["row_id", "baseline_log2FC", "baseline_p_raw", "baseline_q"])
            w.writerows(keep)

    def lt(x, t):
        try:
            return float(x) < t
        except ValueError:
            return False

    def val(x):
        try:
            return float(x)
        except ValueError:
            return 0.0

    # the surgery x time interaction: its count at q < 0.05 sits on a step-up cliff, so the
    # features with the smallest p-values are recorded for comparison, with their direction
    inter = None
    if c_ip and c_ib:
        ranked = sorted((r for r in table if lt(r.get(c_ip, ""), 2)), key=lambda r: float(r[c_ip]))
        inter = {
            "columns_used": {"beta": c_ib, "p": c_ip, "q": c_iq},
            "q_lt_0.05": sum(lt(r.get(c_iq, ""), 0.05) for r in table) if c_iq else None,
            "top20": [{"row_id": str(r[c_id]).strip(), "p": float(r[c_ip]), "sign": 1 if val(r[c_ib]) > 0 else -1}
                      for r in ranked[:20]],
        }
    found = bool(c_q and c_fc)  # without both columns the counts are not found, not zero
    return {
        "columns_used": {"id": c_id, "effect": c_fc, "p": c_p, "q": c_q},
        "interaction": inter,
        "features": len(keep),
        "q_lt_0.05": sum(lt(k[3], 0.05) for k in keep) if found else None,
        "higher_in_surgery_at_q05": sum(lt(k[3], 0.05) and val(k[1]) > 0 for k in keep) if found else None,
        "lower_in_surgery_at_q05": sum(lt(k[3], 0.05) and val(k[1]) < 0 for k in keep) if found else None,
    }


def inputs(arts):
    out = []
    for o in arts:
        a = o["artifact"]
        if not a.get("import_method"):
            continue
        for c in contents(o):
            loc = str(c.get("location") or "")
            if not loc:
                continue
            digests = [c.get("sha256")] if c.get("sha256") else HEX64.findall(a["import_method"])
            out.append({
                "artifact": a["name"],
                "file_name": loc.rstrip("/").split("/")[-1].split("=")[-1],
                "location": loc,
                "held": "community" if loc.startswith("symposium-data:") else "outside",
                "sha256": digests[0] if digests else None,
            })
    return out or None


PATTERN_COLUMNS = ("pattern_id", "theme", "title", "members", "lower", "higher", "mean_log2fc",
                   "tier", "tag", "verdict", "meaning")
EVIDENCE_STATES = ("PROPOSED", "SUPPORTED_STATISTICALLY", "UNTESTED", "CONTRADICTED")
FINDING_FIELDS = ("evidence_state", "evidence_tier", "tag", "genre", "patterns")


def finding_profile(o):
    """RECORD.md, "A finding": the fields an Argument carries its hypothesis in. Returns the fields
    missing, and whether the evidence state is one of the four."""
    h = o.get("artifact") or {}
    missing = [f for f in FINDING_FIELDS if not h.get(f)]
    def word(v):  # a fixed word in canonical form: case, spaces and underscores aside
        return L.canon(str(v or "")).replace(" ", "_")
    return {"name": h.get("name"), "missing": missing,
            "state_ok": word(h.get("evidence_state")) in {word(s) for s in EVIDENCE_STATES},
            "genre_ok": word(h.get("genre")) in ("finding", "assessment")}


def pattern_scan(arts, files):
    """RECORD.md, Interpret: the pattern scan's output Data, its `patterns` table with every
    column named, held as a property or a stored file, and its `pattern_members` file."""
    data = [o for o in arts if "_data_pattern_scan_v" in (o.get("artifact") or {}).get("name", "")]
    if not data:
        return {"present": False, "missing_columns": list(PATTERN_COLUMNS), "members_file": False, "patterns": 0}
    o = max(data, key=lambda x: str(x["artifact"].get("created")))
    tables = embedded_tables(o, "patterns") or file_tables(o, files, "patterns_download")
    cols = {L.canon(c) for c in tables[0][0]} if tables and tables[0] else set()
    names = {str(x.get("name")) for x in o.get("objects", []) if x.get("type") == "Content"}
    return {"present": True, "missing_columns": [c for c in PATTERN_COLUMNS if c not in cols],
            "members_file": any("pattern_members" in n for n in names), "patterns": len(tables[0]) if tables else 0}


def closing_names_pdf(pdf, closing):
    """Whether the closing message names the report file (REPORT.md, "The closing message"): its
    file name appears in the session's last message, whatever form the path takes."""
    return pathlib.PurePath(pdf).name in pathlib.Path(closing).read_text(encoding="utf-8")


def conclusion(arts, run_json, closing, approved_flag, main_only=False):
    rep = [o for o in arts if "report" in o["artifact"].get("name", "") and o["artifact"].get("created")]
    pdf = None
    if run_json and pathlib.Path(run_json).is_file():
        rj = json.loads(pathlib.Path(run_json).read_text(encoding="utf-8"))
        pdf = rj.get("report_pdf")
    # the user approved publishing when the driver wrote its flag file
    approved = (datetime.datetime.fromtimestamp(pathlib.Path(approved_flag).stat().st_mtime, datetime.timezone.utc)
                if approved_flag and pathlib.Path(approved_flag).is_file() else None)
    created = sorted(datetime.datetime.fromisoformat(str(o["artifact"]["created"]).replace("Z", "+00:00"))
                     for o in arts if o["artifact"].get("created"))
    if main_only:
        # interpret: the full report is `report` and the main report its own artifact,
        # `main_report` (RECORD.md)
        main = [o for o in rep if "_main_report_v" in o["artifact"].get("name", "")]
        rep = [o for o in rep if o not in main] if main else []
    sent = bool(closing and pathlib.Path(closing).is_file())
    names_pdf = None if main_only or not (sent and pdf) else closing_names_pdf(pdf, closing)
    return (
        {
            "report_accepted": bool(rep),
            "report_pdf": pdf,
            "report_pdf_exists": bool(pdf and (pathlib.Path(pdf).is_file() or
                                              (pathlib.Path(run_json).parent / pathlib.Path(pdf).name).is_file())),
            "closing_names_pdf": names_pdf,
        },
        {
            "publish_approved_at": approved.isoformat() if approved else None,
            "first_accepted": created[0].isoformat() if created else None,
            "published_before_approval": None if not approved else sum(c < approved for c in created),
        },
    )


# ---------------------------------------------------------------- the record profile
#
# reference/RECORD.md fixes each artifact's topic and the tables inside it. Read by those names
# first; the searches above are the fallback for a record made before the profile.

STAGES = {
    "qc_standards": (["internal_standards", "qc_summary"], ["sample_table"]),
    "merges": (["counts", "candidates", "merge_map"], []),
    "batch": (["check_summary"], []),
    "processing": (["normalization_comparison"], ["filter_table", "processed_filtered", "processed_unfiltered"]),
    "statistics": (["counts"], ["results", "results_unfiltered"]),
    "sensitivity": (["summary"], []),
    "multivariate": (["summary"], []),
    "detection_rate": (["bins", "cumulative"], ["per_feature"]),
    "network_classes": (["summary", "family_sizes", "families", "delta_masses", "composition", "color_key", "unclassified"],
                        ["nodes", "edges", "class_assignments"]),
    "removed_review": (["flagged", "added_back"], []),
}
COLUMNS = {
    ("statistics", "results"): ["row_id", "mz", "rt_min", "retained", "added_back", "removed_by", "primary_log2fc", "primary_p", "primary_q"],
    ("processing", "filter_table"): ["row_id", "retained", "added_back", "removed_by"],
    ("detection_rate", "bins"): ["bin", "features", "features_with_msms", "features_with_library_match"],
    ("network_classes", "summary"): ["item", "value"],
    ("network_classes", "family_sizes"): ["bin", "families"],
    ("network_classes", "delta_masses"): ["label", "mass", "edges"],
    ("network_classes", "composition"): ["class_group", "fine_class", "annotated", "networked", "tested", "significant"],
    ("merges", "candidates"): ["row_id_a", "row_id_b", "class", "decision"],
    ("batch", "check_summary"): ["item", "value"],
}


def by_topic(arts, topic):
    pat = re.compile(r".*_" + re.escape(topic) + r"_v(\d+)$")
    hits = [(int(pat.match(o["artifact"]["name"]).group(1)), o) for o in arts if pat.match(o["artifact"]["name"])]
    return max(hits, key=lambda h: h[0])[1] if hits else None


#: the fetched files (--files), so a table held as a file when published is read in its place
FILES = None


def prop_table(o, prop):
    v = (o or {}).get("artifact", {}).get(prop) if o else None
    if not isinstance(v, str) or "\n" not in v:
        # held as a file when published (Symposium's SIZING.md): `<prop>_download`
        return file_table(o, FILES, prop) if o and FILES else None
    try:
        rows = list(csv.DictReader(io.StringIO(v)))
    except csv.Error:
        return None
    return rows or None


def file_table(o, files, name):
    if not o:
        return None
    tabs = file_tables(o, files, f"{name}_download")
    return max(tabs, key=len) if tabs else None


def body_text(o, files):
    """An artifact's full text: its `text`, or, where publishing held the body as a file
    (`text_download`, Symposium's SIZING.md), that file's text when it was fetched, else the
    `text` (the summary) as the best there is."""
    if not o:
        return None
    a = o["artifact"]
    if files and any(c.get("name") == "text_download" for c in contents(o)):
        for p in sorted(pathlib.Path(files).glob(f"{a['name']}.text_download*")):
            try:
                return p.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                continue
    return a.get("text") or ""


#: Symposium's EMBED_REVIEW (tools/symposium_rules/validate.py), measured as it measures
EMBED_REVIEW = 50 * 1024


def oversize(arts):
    """Each artifact over EMBED_REVIEW, with its size in KB, largest first: a note, never a stop."""
    sized = [(len(json.dumps(o)), o["artifact"]["name"]) for o in arts]
    return [f"{n} ({s // 1024} KB)" for s, n in sorted(sized, reverse=True) if s > EMBED_REVIEW]


def shared_files(arts):
    """Each stored file more than one Content of the run cites: "<location>: <artifact>.<content>,
    ..." (Symposium's SIZING.md, "Files": each Content of each artifact cites a file of its own)."""
    by = {}
    for o in arts:
        for c in contents(o):
            location = str(c.get("location", ""))
            if location.startswith("symposium-data:"):
                by.setdefault(location, []).append(f"{o['artifact']['name']}.{c.get('name')}")
    return [f"{loc}: {', '.join(sorted(who))}" for loc, who in sorted(by.items()) if len(who) > 1]


def record_shape(arts, files):
    """What the profile requires and the record lacks, as a list of short descriptions."""
    missing = []
    goal = by_topic(arts, "goal")
    if not goal or goal["artifact"].get("type") != "ResearchGoal":
        missing.append("goal")
    else:
        for k in ("skill", "mode", "short_name", "task"):
            if not goal["artifact"].get(k):
                missing.append(f"goal.{k}")
    if not by_topic(arts, "input_feature_table"):
        missing.append("input_feature_table")
    for stage, (props, fls) in STAGES.items():
        if not by_topic(arts, f"analysis_{stage}"):
            missing.append(f"analysis_{stage}")
        d = by_topic(arts, f"data_{stage}")
        if not d:
            missing.append(f"data_{stage}")
            continue
        names = {c.get("name") for c in contents(d)}
        for pr in props:
            if f"{pr}_download" in names:
                continue  # held as a file when published: either form is the table
            if pr not in d["artifact"]:
                missing.append(f"data_{stage}.{pr}")
            elif f"{pr}_csv" not in names:
                missing.append(f"data_{stage}.{pr}_csv")
        for fl in fls:
            if f"{fl}_download" not in names:
                missing.append(f"data_{stage}.{fl}_download")
        for (st, tab), cols in COLUMNS.items():
            if st != stage:
                continue
            moved = f"{tab}_download" in names
            t = prop_table(d, tab) if tab in props and not moved else file_table(d, files, tab)
            if t is None:
                # a file not fetched is not held against the run; an embedded table that will
                # not parse, or a fetched file that will not, is
                if (tab in props and not moved) or (files and any(pathlib.Path(files).glob(f"{d['artifact']['name']}.{tab}_download*"))):
                    missing.append(f"data_{stage}.{tab} (unreadable)")
                continue
            have = {k.strip() for k in t[0]}
            for c in cols:
                if c not in have:
                    missing.append(f"data_{stage}.{tab}.{c}")
    # the hand-off note is the technical report's own section; an older record's separate
    # `handoff` artifact is neither required nor counted against the run
    if not by_topic(arts, "technical_report"):
        missing.append("technical_report")
    return missing


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--library", required=True)
    ap.add_argument("--interpretation")
    ap.add_argument("--files")
    ap.add_argument("--run-dir", action="append", default=[],
                    help="a run's folder files (run.json, the report PDF); analyze's first")
    ap.add_argument("--closing", action="append", default=[])
    ap.add_argument("--approved", action="append", default=[],
                    help="the driver's flag file, written when the user approved publishing; analyze's first")
    ap.add_argument("--short-name", default="")
    ap.add_argument("--interpretation-short-name", default="")
    ap.add_argument("--events", action="append", default=[])
    ap.add_argument("--events-interpret", action="append", default=[])
    ap.add_argument("--analysis-goal", action="append", default=[],
                    help="an analyze goal: for analyze, the one compared; for interpret, read from analysis_sources when not given")
    ap.add_argument("--out", required=True)
    ap.add_argument("--per-feature")
    a = ap.parse_args()
    lib, analysis_goal = analysis_of(a.library, load_record(a.library, ""), a.short_name,
                                     a.analysis_goal[0] if a.analysis_goal else None)
    itp = load_record(a.interpretation, "")
    F = a.files
    global FILES
    FILES = F

    def T(must, must_not=(), prefer_file=False, prop=None, content=None):
        return find_table(lib, F, must, must_not, prefer_file, prop, content)

    P = lambda topic: by_topic(lib, topic)
    filt = file_table(P("data_processing"), F, "filter_table")
    for o in ([] if filt else lib):
        if o["artifact"].get("type") != "Data":
            continue
        for c in contents(o):
            if "filter" in c.get("name", "") and "table" in c.get("name", ""):
                tabs = file_tables(o, F, c["name"])
                if tabs:
                    filt = max(tabs, key=len)
    filt = filt or T(["filter"], ["candidate", "merge"], content="download") or T(["filter"], ["candidate", "merge"], prefer_file=True)
    fc = None
    if filt:
        fc = {"features_in": len(filt)}
        n = added_back_count(filt)
        if n is not None:
            fc["added_back"] = n
    status = None
    cs = prop_table(by_topic(lib, "data_batch"), "check_summary")
    if cs:
        st = {str(r.get("item")).strip(): str(r.get("value")).strip() for r in cs}.get("status")
        status = st or None
    if not status:
        # the batch stage's decision record, block `batch_correction`, where `check_summary` is not
        # there: its values, read as the stage stated them
        bc = decision_block((by_topic(lib, "analysis_batch") or {}).get("artifact", {}).get("procedure"),
                            "batch_correction")
        status = "; ".join(v for v in (bc or {}).values() if v) or None
    # the normalization applied: the processing stage's decision record, `normalization.method`
    nb = decision_block((by_topic(lib, "analysis_processing") or {}).get("artifact", {}).get("procedure"),
                        "normalization")
    norm = (nb or {}).get("method") or None
    m = (by_topic(lib, "data_merges") or {}).get("artifact", {}).get("merge_map")  # published empty when none was applied
    mmap = list(csv.DictReader(io.StringIO(m))) if isinstance(m, str) else T(["merge"], prop="map")
    has_map = mmap is not None or any("merge" in words(o) and "map" in words(o) for o in lib)
    # the primary per-feature results are the table, among those the record holds, that carries a
    # plainly named baseline q column; of several, the one for the primary family (not the
    # unfiltered table) and, after that, the largest
    pf, best = file_table(P("data_statistics"), F, "results"), None
    for o in ([] if pf else lib):
        if o["artifact"].get("type") != "Data":
            continue
        for tab in file_tables(o, F) + embedded_tables(o):
            if not tab:
                continue
            cols = [k.strip().lower() for k in tab[0]]
            if not any(re.fullmatch(p, c) for p in Q_COLS[:2] for c in cols):
                continue
            # the abundance results carry an effect size; a detection table carries only p and q
            has_fc = any(re.fullmatch(p, c) for p in FC_COLS[:2] for c in cols)
            key = (has_fc, "unfiltered" not in words(o), len(tab))
            if best is None or key > best:
                pf, best = tab, key
    run_json = [str(pathlib.Path(d) / "run.json") for d in a.run_dir]
    c1, t1 = conclusion(lib, run_json[0] if run_json else None, a.closing[0] if a.closing else None,
                        a.approved[0] if a.approved else None)
    analyze = {
        "inputs": inputs(lib),
        "procedures": [o["artifact"]["name"] for o in lib if o["artifact"].get("type") == "Analysis"] or None,
        "filter_counts": fc,
        "batch_correction_check": {"status": status} if status else None,
        "normalization": norm,
        "feature_merge_candidates": len(prop_table(P("data_merges"), "candidates") or T(["merge"], prop="candidate") or T(["merge", "candidate"]) or []) or None,
        "feature_merge_map_rows": len(mmap or []) if has_map else None,
        "per_feature": per_feature(pf, a.per_feature),
        "detection_rate_bins": keyed_first(prop_table(P("data_detection_rate"), "bins") or T(["detection"], prop="bins"), key="bin"),
        "detection_rate_cumulative": keyed_first(prop_table(P("data_detection_rate"), "cumulative") or T(["detection"], prop="cumulative"), key="bin"),
        "network_summary": keyed_first(prop_table(P("data_network_classes"), "summary") or T(["network"], prop="summary"), key="item"),
        "network_family_sizes": keyed_first(prop_table(P("data_network_classes"), "family_sizes") or T(["network"], prop="family_size"), key="bin"),
        "network_delta_masses": keyed_first(prop_table(P("data_network_classes"), "delta_masses") or T(["network"], prop="delta"), ("mass", "edges"), key="label"),
        "compound_class_composition": {
            f"{r.get('class_group')} / {r.get('fine_class')}": {k: L.num(r.get(k)) for k in ("annotated", "networked", "tested", "significant")}
            for r in (prop_table(P("data_network_classes"), "composition") or T(["class"], prop="composition") or T(["class", "composition"]) or [])
        } or None,
        "record_shape_missing": record_shape(lib, F),
        "over_embed_review": oversize(lib),
        "shared_files": shared_files(lib),
        "artifacts": len(lib),
        "stored_files": sum(1 for o in lib for c in contents(o) if str(c.get("location", "")).startswith("symposium-data:")),
        "conclusion": c1,
        "intake": intake(a.run_dir[0] if a.run_dir else None),
        "publish_timing": t1,
        "tenet": symposium(a.library, "check-goal", "--goal", analysis_goal) if analysis_goal else None,
    }
    # isolation at Bounded Publish (reuse declined): the analysis's own artifacts cite only its own goal
    rj = load_run_json(a.run_dir[0] if a.run_dir else None)
    lib_owned = {o["artifact"]["name"] for o in lib if analysis_goal in
                 {str(g).lstrip("@") for g in (o["artifact"].get("serves_goals") or [])}}
    analyze["reuse"] = None if rj is None else rj.get("reuse")  # None, not found, where absent
    analyze["captured_sites"] = captured_sites(a.run_dir[0] if a.run_dir else None) if rj is not None else None
    analyze["graph_call_sites"] = graph_sites(a.run_dir[0] if a.run_dir else None)
    analyze["isolation_violations"] = [list(x) for x in outside_citations(
        [o for o in lib if o["artifact"]["name"] in lib_owned], lib_owned | {analysis_goal})] if analysis_goal else None
    facts = {"source": {"library": a.library, "interpretation": a.interpretation}, "analyze": analyze}

    if a.interpretation:
        def pubs(arts):
            out = []
            for o in arts:
                if o["artifact"].get("type") != "ScientificPublication":
                    continue
                # the whole artifact: a paper may carry its identifier in any field or Content
                out.append(json.dumps(o, ensure_ascii=False).lower())
            return out

        # The interpretation run is its goal. Which analyses and literature it may read is
        # INTERPRET-MODE.md's "What interpret reads"; every graph is Symposium's.
        full = load_record(a.library, "")
        fullnames = {o["artifact"]["name"]: o for o in full}
        igoals = skill_goals(a.interpretation, "interpret")
        itp_names = {o["artifact"]["name"]: o for o in itp}
        if a.interpretation_short_name:
            igoals = [g for g in igoals if itp_names.get(g, {}).get("artifact", {}).get("short_name") == a.interpretation_short_name]
        if len(igoals) > 1:
            sys.exit(f"the community holds {len(igoals)} interpretations; name one with --interpretation-short-name: {igoals}")
        igoal = itp_names.get(igoals[0]) if igoals else None
        igname = igoals[0] if igoals else None
        ga = (igoal or {}).get("artifact", {})
        sources = ga.get("analysis_sources") if isinstance(ga.get("analysis_sources"), list) else []
        lit = ga.get("literature_sources") if isinstance(ga.get("literature_sources"), list) else None
        goal_profile = {k: k in ga for k in ("skill", "mode", "short_name", "task",
                                             "analysis_sources", "literature_sources")}
        goal_profile["analysis_sources_entries"] = bool(sources) and all(
            isinstance(e, dict) and {"community", "goal", "technical_report"} <= set(e) for e in sources)
        chosen = a.analysis_goal or [e.get("goal") for e in sources if isinstance(e, dict) and e.get("goal")]
        chosen = [g for g in chosen if g in fullnames]
        names = lambda v: {n.lstrip("@") for n in re.findall(r"@[A-Za-z0-9_\-]+", json.dumps(v))} if v else set()
        belongs = graph_names(a.library, chosen)
        # Artifacts of every other analysis in the library (earlier runs' among them), and any
        # interpretation artifact that names one anywhere: fields, Contents, prose, links.
        analyze_goals = set(skill_goals(a.library, "analyze"))
        other_goals = sorted(analyze_goals - set(chosen))
        foreign = graph_names(a.library, other_goals) - belongs if other_goals else set()
        mine_names = graph_names(a.interpretation, [igname]) if igname else set()
        owned = {o["artifact"]["name"] for o in itp if igname in
                 {str(g).lstrip("@") for g in (o["artifact"].get("serves_goals") or [])}}
        mine = [itp_names[n] for n in sorted(owned | ({igname} if igname else set()))]
        foreign_refs = sorted({(o["artifact"]["name"], n) for o in mine for n in foreign
                               if re.search(r"(?<![A-Za-z0-9_\-])" + re.escape(n) + r"(?![A-Za-z0-9_\-])", json.dumps(o, ensure_ascii=False))})
        lib_re = re.compile(r"/v1/communities/([A-Za-z0-9_]+)/artifacts/([A-Za-z0-9_\-]+)")
        # every analysis artifact the run cites — by data-server location, inputs or a Ground
        analysis_names = analyze_goals | {n for n, o in fullnames.items() if
                                          {str(g).lstrip("@") for g in (o["artifact"].get("serves_goals") or [])} & analyze_goals}
        cites, links = set(), []
        for o in mine:
            h = o["artifact"]
            links += [m.groups() for c in contents(o) for m in lib_re.finditer(str(c.get("location", "")))]
            cites |= names(h.get("inputs")) | names(h.get("used_models")) | ground_citations(o)
            cites |= {str(h.get(k)).lstrip("@") for k in ("produced_by", "extracted_from") if h.get(k)}
        cites |= {name for _, name in links}
        targets = sorted(cites & analysis_names)
        # P24 isolation: what the run cites is its own, in a chosen analysis's graph, or literature
        # from its literature sources (the ScientificPublications in the graphs of the
        # interpretation goals they name); a link into another community counts where that
        # community is a library of a chosen analysis or a literature community
        lit_names = set()
        lit_communities = set()
        if lit:
            here = [e for e in lit if isinstance(e, str)]
            lit_communities = {e.split(":", 1)[0] for e in here}
            named = [e.split(":", 1)[1] for e in here if ":" in e]
            pool = named or [g for g in skill_goals(a.interpretation, "interpret") if g != igname]
            pool = [g for g in pool if g in itp_names]
            lit_names = graph_names(a.interpretation, pool, "ScientificPublication") if pool else set()
        source_communities = {e.get("community") for e in sources if isinstance(e, dict)}
        isolation = sorted(
            n for n in cites
            if n not in owned and n not in belongs and n not in lit_names
            and not any(name == n and (comm in source_communities or comm in lit_communities)
                        for comm, name in links)
        )
        started = str(ga.get("created", ""))
        # the analysis is only read: nothing published since the interpretation goal serves an
        # analyze goal, and nothing at all is published in the library
        later = [o for o in full if started and str(o["artifact"].get("created", "")) >= started]
        analysis_writes = sorted(o["artifact"]["name"] for o in later if o["artifact"]["name"] in analysis_names)
        library_writes = len(later) if started else None
        # this run is its goal's graph
        igraph = [itp_names[n] for n in sorted(mine_names) if n in itp_names] if igname else itp
        args = [o for o in mine if o["artifact"].get("type") == "Argument"]
        c2, t2 = conclusion(mine, run_json[1] if len(run_json) > 1 else None, None,
                            a.approved[1] if len(a.approved) > 1 else None, main_only=True)
        facts["interpret"] = {
            "findings": [{"name": o["artifact"]["name"], "title": o["artifact"].get("title"),
                          "claim": next((x.get("claim") for x in o.get("objects", []) if x.get("name") == o["artifact"].get("primary_assertion")), None),
                          "verdict": str(o["artifact"].get("verdict", ""))[:300],
                          "evidence_state": o["artifact"].get("evidence_state"),
                          "genre": o["artifact"].get("genre")} for o in args],
            "finding_profiles": [finding_profile(o) for o in args],
            "pattern_scan": pattern_scan(mine, F),
            "conjectures": [o["artifact"].get("title") for o in mine
                            if o["artifact"].get("type") == "NonGroundable" and "report" not in o["artifact"]["name"]],
            "interpretation_sources": sorted(set(pubs(igraph))),
            "analysis_goals": chosen,
            "analysis_goal": chosen[0] if chosen else None,
            "goal_profile": goal_profile,
            "literature_sources": lit,
            "isolation_violations": isolation if igname else None,
            "pointers_to_library": len(targets),
            "pointers_outside_analysis": sorted(set(t for t in targets if t not in belongs)) if chosen else None,
            "library_writes": library_writes,
            "analysis_writes": analysis_writes if started else None,
            "tenet": symposium(a.interpretation, "check-goal", "--goal", igname) if igname else None,
            "other_analysis_artifacts": len(foreign) if chosen else None,
            "references_to_other_analyses": [list(r) for r in foreign_refs] if chosen else None,
            "arguments_in_library": sum(1 for o in full if o["artifact"].get("type") == "Argument"
                                        and o["artifact"]["name"] in analysis_names),
            "artifacts": len(mine),
            "over_embed_review": oversize(mine),
            "stored_files": sum(1 for o in mine for c in contents(o) if str(c.get("location", "")).startswith("symposium-data:")),
            "conclusion": c2,
            "intake": intake(a.run_dir[1] if len(a.run_dir) > 1 else None),
            "main_report_text": max(((str(o["artifact"].get("created")), body_text(o, F)) for o in mine
                                     if "_main_report_v" in o["artifact"].get("name", "")), default=(None, None))[1],
            "publish_timing": t2,
            "captured_sites": captured_sites(a.run_dir[1] if len(a.run_dir) > 1 else None),
            "graph_call_sites": graph_sites(a.run_dir[1] if len(a.run_dir) > 1 else None),
        }
    pathlib.Path(a.out).write_text(json.dumps(facts, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    absent = [f"{m}.{k}" for m in facts if m != "source" for k, v in facts[m].items() if v is None]
    print(f"wrote {a.out}; absent: {absent or 'none'}")


if __name__ == "__main__":
    main()
