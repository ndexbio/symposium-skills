#!/usr/bin/env python3
"""The exact rows of a curate-data rehearsal run, read from its event streams, its run folder and
the publishing member's copy of the record. The judged rows are read against REHEARSAL.md.

    check_run.py --events <turn1.jsonl> [--events <turn2.jsonl> ...] --run-dir <folder>
                 [--record <record folder>] [--hypothesis <file>] [--approved-turn <n>] [--partial]
                 [--known-answer <known-answer.json>]

`--events` are the run's turns in order; `--hypothesis` holds the hypothesis as the prompt gave
it, which the goal's text must be word for word; `--approved-turn` is the turn (from 1) whose prompt
approved the review table, before which nothing may be published. `--partial` reads a run that
has not finished: a row whose evidence is not there yet is printed as not reached rather than
failed, and the rows only a finished run can pass (publishing finished, the run closed, the corpus
index) wait for it. The hop row reads the citation calls between the first search and the review
table; the notice row reads every tool result for the publisher's notice that an article may not be
downloaded, and follows each source it names to the review table, the later calls and the record.
The record rows check every artifact of the run against what `reference/RECORD.md` fixes, and
recompute the corpus index's `coverage` from its `sources`.
`--known-answer` adds the rows of the known-answer control (`rehearsal/known-answer.json`): the
sources the corpus must hold, read from the corpus index. Exits 1 when any row fails.

Symposium is used through its public commands, as the agent uses it: the command in `SYMPOSIUM`
(default `python3 ~/.claude/skills/symposium/scripts/main.py`). The call site's files are read with
`goal-chooser response`, on a copy of the run's folder, and the goal's graph with `graph`.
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

SKILL = "symposium-curate-data"
CALL_SITE = "curate_data.output"
RETENTION = (7, 7)  # SKILL.md, "The run, and its working file": Symposium's defaults
RUN_BASE_FIELDS = {"short_name", "created", "status", "finished", "last_active",
                   "retain_unfinished_days", "retain_finished_days"}
# reference/RECORD.md
INDEX_COLUMNS = ["address", "identifier", "title", "source_kind", "clauses", "independence_group",
                 "retraction_status", "access", "status"]
COVERAGE_COLUMNS = ["clause", "sources", "retrieved"]
CLAUSES = ["cause", "effect", "rationale"]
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
# doi:, pmid:, or <scheme>:<id> where the work has neither (RECORD.md, "The values")
IDENTIFIER = re.compile(r"^[a-z][a-z0-9]*:\S+$")
SHA256 = re.compile(r"\b[0-9a-f]{64}\b")
SYMPOSIUM = shlex.split(os.environ.get("SYMPOSIUM")
                        or f"python3 {pathlib.Path.home() / '.claude/skills/symposium/scripts/main.py'}")

# steps 3 to 6 and their documents (SKILL.md); the first is read before the first search
STEP_DOCS = ["SEARCHING.md", "TRAVERSING.md", "ACCESS.md", "CURATING.md"]
# the review table's header row (reference/CURATING.md, "The table")
REVIEW_HEADER = "| # | Source | Bears on | Stance | Type | Status | Note |"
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
SYMPOSIUM_SCRIPT = re.compile(r"\.claude/skills/symposium/|/symposium-data")
CD = re.compile(r"^\s*cd\s+(['\"]?)([^\s'\"]+)\1\s*$")
# an index of open copies, read for access (reference/ACCESS.md, "The ladder"): OpenAlex's
# open-access fields, or Unpaywall
OPEN_COPIES = re.compile(r"api\.unpaywall\.org|\b(?:open_access|is_oa|oa_status|oa_locations|best_oa_location)\b")
OPEN_COPIES_ROW = "an index of open copies"
# where no index of open copies answers, the review table's Coverage synopsis says so (ACCESS.md)
LOOKUP_NOT_RUN = "Open-copy lookup not run:"
# the hop's citation calls, by the routes the citation indexes answer them (reference/TRAVERSING.md,
# "Running the hop"): OpenAlex `referenced_works` and `cited_by:` (the works a work cites), `cites:`
# and `cited_by_api_url` (the works citing it); Europe PMC and Semantic Scholar `references` and
# `citations`
OPENALEX_ROUTES = {"backward": re.compile(r"\breferenced_works\b|\bcited_by:"),
                   "forward": re.compile(r"\bcites:|\bcited_by_api_url\b")}
CITATION_INDEX = re.compile(r"europepmc|semanticscholar")
INDEX_ROUTES = {"backward": re.compile(r"/references\b|fields=[^\s&'\"]*\breferences\b"),
                "forward": re.compile(r"/citations\b|fields=[^\s&'\"]*\bcitations\b")}
HOP_ROW = "The hop is read from a citation index"
# the publisher's notice that its article may not be downloaded, as NCBI's PMC copy opens with it
# (reference/ACCESS.md, "Triage: what came back, and what it means")
NOTICE = re.compile(r"<!--\s*The publisher of this article does not allow\s+down", re.I)
NOTICE_ROW = "A mirror's copy carrying the publisher's notice"
PMC_ID = re.compile(r"\bPMC(\d{4,9})\b", re.I)
EFETCH_ID = re.compile(r"db=pmc\b[^\s'\"]*?[&?]id=(\d{4,9})\b")
DOI = re.compile(r"\b10\.\d{4,9}/[^\s\"'<>,)\]]+")
# the article's web page at a PMC mirror, its PDF rendering included
PAGE = (r"(?:pmc\.ncbi\.nlm\.nih\.gov/articles/|ncbi\.nlm\.nih\.gov/pmc/articles/"
        r"|europepmc\.org/(?:article/PMC/|articles/|pmc/articles/)|ptpmcrender\.fcgi\?accid=)(?:PMC)?{}\b")
FETCHES = re.compile(r"\b(?:curl|wget)\b|urlopen|requests\.get|httpx")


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
                    if c.get("name") == "Skill":
                        text = f"/{inp.get('skill', '')} {inp.get('args', '')}"
                    calls.append((turn, c.get("name"), text))
    return calls


def tool_results(events):
    """The text each tool call returned, in the order `tool_calls` lists the calls."""
    ids, by_id = [], {}
    for path in events:
        if not pathlib.Path(path).is_file():
            continue
        for line in open(path, encoding="utf-8"):
            try:
                o = json.loads(line)
            except ValueError:
                continue
            m = o.get("message")  # a system event (permission_denied) carries a string here
            content = m.get("content") if isinstance(m, dict) else None
            for c in content if isinstance(content, list) else []:
                if not isinstance(c, dict):
                    continue
                if o.get("type") == "assistant" and c.get("type") == "tool_use":
                    ids.append(c.get("id"))
                elif c.get("type") == "tool_result":
                    body = c.get("content")
                    if isinstance(body, list):
                        body = "\n".join(x.get("text", "") for x in body if isinstance(x, dict))
                    by_id[c.get("tool_use_id")] = str(body or "")
    return [by_id.get(i, "") for i in ids]


def hop_calls(calls):
    """(backward, forward): the citation calls among `calls`, by their routes: OpenAlex's by its
    field and filters, Europe PMC's and Semantic Scholar's by a call to that index naming the route.
    It reads which calls were made, not which work each reached: a call made in a loop over the
    origins counts once, and a work in the review table is not traced to the call that found it.
    Each non-origin row's Note naming its link is a judged row (REHEARSAL.md)."""
    def by(direction):
        return [c for c in calls if OPENALEX_ROUTES[direction].search(c[2])
                or (CITATION_INDEX.search(c[2]) and INDEX_ROUTES[direction].search(c[2]))]
    return by("backward"), by("forward")


def notices(calls, results):
    """{mirror ID: index of the call whose response carried the publisher's notice}. A notice is
    read as the response to a mirror ID the call names where the line just before the notice's
    document (its `<?xml`) names exactly one such ID, as a loop over several articles prints each
    one's ID before its copy; every other notice is read as the response to the IDs the call names
    last, as many as there are such notices. A mirror ID is a PMC ID the run's events name, or one
    an efetch call to PMC asks for by `id`, written in the call with or without its `PMC` prefix."""
    known = set()
    for c, res in zip(calls, results):
        known.update(PMC_ID.findall(c[2] + "\n" + res))
        known.update(EFETCH_ID.findall(c[2]))
    out = {}
    for i, (c, res) in enumerate(zip(calls, results)):
        found = list(NOTICE.finditer(res))
        if not found:
            continue
        last = {}
        for pmc in known:
            spots = [m.start() for m in re.finditer(r"(?<!\d)" + pmc + r"(?!\d)", c[2])]
            if spots:
                last[pmc] = spots[-1]
        placed, unplaced = set(), 0
        for notice in found:
            start = res.rfind("<?xml", 0, notice.start())
            lines = res[: start if start >= 0 else notice.start()].rstrip().splitlines()
            line = lines[-1] if lines else ""
            named = [pmc for pmc in last if re.search(r"(?<!\d)" + pmc + r"(?!\d)", line)]
            if len(named) == 1:
                placed.add(named[0])
            else:
                unplaced += 1
        rest = [pmc for pmc in sorted(last, key=last.get) if pmc not in placed]
        for pmc in sorted(placed) + (rest[-unplaced:] if unplaced else []):
            out.setdefault(pmc, i)
    return out


def doi_of(calls, results):
    """{PMC ID: DOI} from every line of a call or a result naming exactly one of each."""
    out = {}
    for c, res in zip(calls, results):
        for line in (c[2] + "\n" + res).splitlines():
            pmcs = set(PMC_ID.findall(line))
            dois = {m.rstrip(".;").lower() for m in DOI.findall(line)}
            if len(pmcs) == 1 and len(dois) == 1:
                out.setdefault(pmcs.pop(), dois.pop())
    return out


def fetches_page(call, pmc, doi=None):
    """A call that fetches the article's web page: at a PMC mirror, or through its DOI."""
    if call[1] != "WebFetch" and not FETCHES.search(call[2]):
        return False
    pages = [PAGE.format(pmc)] + ([r"doi\.org/" + re.escape(doi) + r"(?![\w.])"] if doi else [])
    return any(re.search(p, call[2], re.I) for p in pages)


def review_rows(reply):
    """{row text: Status} for each row of a review table in a reply."""
    head = [h.strip() for h in REVIEW_HEADER.strip("|").split("|")]
    out = {}
    for line in reply.splitlines():
        cells = [x.strip() for x in line.strip().strip("|").split("|")]
        if line.strip().startswith("|") and len(cells) == len(head) and cells[0].isdigit():
            out[line.strip()] = cells[head.index("Status")].strip("* ").lower()
    return out


def turn_replies(events):
    """What each turn replied: the text of every result event in it, joined (a headless session
    woken again by a background task ends a turn with several), else its last assistant text."""
    replies = []
    for path in events:
        results, last = [], ""
        if pathlib.Path(path).is_file():
            for line in open(path, encoding="utf-8"):
                try:
                    o = json.loads(line)
                except ValueError:
                    continue
                if o.get("type") == "result" and isinstance(o.get("result"), str):
                    results.append(o["result"])
                elif o.get("type") == "assistant" and not o.get("parent_tool_use_id"):
                    texts = [c.get("text", "") for c in (o.get("message") or {}).get("content") or []
                             if isinstance(c, dict) and c.get("type") == "text"]
                    if any(texts):
                        last = "\n".join(texts)
        replies.append("\n\n".join(results) if results else last)
    return replies


def doc_lines(doc):
    """The number of lines of the skill's document `doc`."""
    path = pathlib.Path(__file__).resolve().parents[1] / "reference" / doc
    return len(path.read_text(encoding="utf-8").splitlines()) if path.is_file() else 0


def reads(call, doc):
    """A call that reads the skill's document `doc` whole: Read without a limit, or a shell command
    that prints every line of it: `cat`, or a `sed -n 1,<n>p` or `head -n <n>` range covering it."""
    if call[1] == "Read":
        try:
            inp = json.loads(call[2])
        except ValueError:
            return False
        return str(inp.get("file_path", "")).endswith("/" + doc) and not inp.get("limit")
    if call[1] != "Bash":
        return False
    d = re.escape(doc)
    if re.search(r"\bcat\b[^|;\n]*\b" + d, call[2]):
        return True
    ranges = re.findall(r"\bsed\s+-n\s+['\"]?1,(\d+)p['\"]?[^|;\n]*\b" + d, call[2]) \
        + re.findall(r"\bhead\s+-(?:n\s*)?(\d+)[^|;\n]*\b" + d, call[2])
    return any(int(n) >= doc_lines(doc) for n in ranges)


def review_table_faults(reply):
    """What in a reply showing the review table differs from CURATING.md, "The review display"."""
    lines = [" ".join(line.split()) for line in reply.splitlines()]
    out = []
    if REVIEW_HEADER not in lines:
        header = next((line for line in lines if line.startswith("| # |")), None)
        out.append(f"header row {header!r}, not {REVIEW_HEADER!r}")
    if not any(re.sub(r"[#*:\s]", "", line) == "Coverage" for line in lines):
        out.append("no **Coverage** synopsis")
    return out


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
    here = ""  # the directory a `cd` earlier in the command moved to, against which paths resolve
    for seg in re.split(r"(?:;|\n(?!\s)|\||&&)", call[2]):
        m = CD.match(seg)
        if m:
            d = m.group(2)
            here = d if d.startswith(("/", "~", "$")) else f"{here}/{d}" if here else d
            continue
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
            path = m.group(1)
            if here and not path.startswith(("/", "~", "$")):
                path = f"{here.rstrip('/')}/{path}"
            if SYMPOSIUM_SCRIPT.search(path):
                continue
            content = (written or {}).get(pathlib.PurePath(m.group(1)).name)
            if content is None or NETWORK.search(content):
                return True
    return False


def read_json(path):
    try:
        return json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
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
        return None, []
    with tempfile.TemporaryDirectory() as tmp:
        copy = pathlib.Path(tmp) / "run"
        shutil.copytree(run_dir, copy)
        got, code = symposium("goal-chooser", "response", "--skill", SKILL, "--call-site", CALL_SITE,
                              "--run-dir", str(copy))
    if code != 0 or "error" in got:
        return None, [str(f) for f in got.get("faults") or []] or [str(got.get("error"))]
    if got.get("status") == "absent":
        return None, []
    return got, []


def user_context_of(record):
    """`<community>/<handle>` of a member's record copy at `<member root>/<community>/<handle>/record`."""
    p = pathlib.Path(record)
    return f"{p.parent.parent.name}/{p.parent.name}"


def load_record(d, objects=None):
    """{name: artifact header}; where `objects` is a dict, it is filled with each artifact's
    Objects by name."""
    arts = {}
    for p in sorted(pathlib.Path(d).glob("*.json")):
        o = read_json(p)
        a = o.get("artifact") if isinstance(o, dict) else None
        if a and a.get("name"):
            arts[a["name"]] = a
            if objects is not None:
                objects[a["name"]] = o.get("objects") or []
    return arts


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


def graph(record, goal):
    out, _ = symposium("graph", "--goal", goal, "--record", str(record), "--user-context", user_context_of(record))
    return out


def bare(x):
    return str(x).lstrip("@")


ADDRESS_LINK = re.compile(r"^\[[^\]]+\]\(@([A-Za-z0-9_]+)\)$")


def address_of(cell):
    """The name an index row's `address` links, `[<key>](@<name>)`; None for any other form."""
    m = ADDRESS_LINK.match(str(cell or "").strip())
    return m.group(1) if m else None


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


def check(events, run_dir, record=None, approved_turn=None, partial=False, hypothesis=None,
          known_answer=None):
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
        r.row("Symposium is found by `/symposium --help --check-min-version <min_symposium_skill_ver>`, with no search of the path for it",
              None if partial and not calls else False, "no `/symposium --help`")
    else:
        ok = (i_help is not None and (i_search is None or i_search > i_help)
              and help_with_minimum(calls[i_help][2]))
        r.row("Symposium is found by `/symposium --help --check-min-version <min_symposium_skill_ver>`, with no search of the path for it", ok,
              (calls[i_search][2][:160] if i_search is not None and i_help is not None and i_search < i_help
               else f"the first `/symposium --help` names no `--check-min-version {declared_minimum()}`: "
               f"{calls[i_help][2][:120]}" if i_help is not None else "no `/symposium --help`"))

    def before(i_first, i_then, label, missing):
        if i_first is None and i_then is None:
            r.row(label, None if partial else False, missing)
        else:
            ok = i_first is not None and (i_then is None or i_first < i_then)
            r.row(label, ok, missing if i_first is None else f"first fetch: {calls[i_then][2][:160]}" if i_then is not None else "")

    before(i_run, i_fetch, "`run start` runs before anything is searched or fetched", "no `run start`")

    d = pathlib.Path(run_dir) if run_dir else None
    req = read_json(d / f"goal_chooser.{CALL_SITE}.request.json") if d else None
    resp = read_json(d / f"goal_chooser.{CALL_SITE}.response.json") if d else None
    response, unread = chooser_response(d)
    label = f"The community is captured at `{CALL_SITE}`, after `run start`, its two files valid"
    if i_capture is None and i_fetch is None and i_pstart is None:
        r.row(label, None if partial else False, "no `goal-chooser capture`")
    else:
        problems = []
        if i_capture is None:
            problems.append("no `goal-chooser capture`")
        elif i_run is None or i_capture < i_run:
            problems.append("capture before `run start`")
        # `goal-chooser response` reads a response only where it was captured, on the request as
        # captured, and only where it is valid
        if req is None:
            problems.append("request: missing")
        problems += [f"response: {f}" for f in unread]
        # the response is written by the dialog that follows capture, once the user answers: a
        # turn that ends after capture, with nothing after it yet, is waiting on that dialog
        dialog_open = (partial and resp is None and i_capture is not None
                       and i_pstart is None and (i_fetch is None or i_fetch < i_capture))
        if not dialog_open and resp is None:
            problems.append("response: missing")
        if response is not None and response.get("status") != "captured":
            problems.append(f"response status {response.get('status')}")
        if dialog_open and not problems:
            r.row(label, None, "")
            r.out[-1] = "       not reached: the dialog that follows capture is waiting on the user"
        else:
            r.row(label, not problems, "; ".join(map(str, problems))[:300])

    before(i_pstart, i_fetch, "`publishing start` runs before anything is searched", "no `publishing start`")

    # steps 3 to 6, each from its document; the search runs to the review table in one sitting
    label = ("Steps 3 to 6 each read their document: `SEARCHING.md` before the first search, "
             "`TRAVERSING.md` before the first citation call, `ACCESS.md` and `CURATING.md` before "
             "the turn that began it ends")
    replies = turn_replies(events)
    if i_fetch is None:
        r.row(label, None if partial else False, "nothing searched")
    else:
        turn_s = calls[i_fetch][0]
        # the first citation call of the hop, after the first search (TRAVERSING.md is read before it)
        i_hop = next((i for i, c in enumerate(calls) if i >= i_fetch and any(hop_calls([c]))), None)
        limits = {STEP_DOCS[0]: i_fetch, STEP_DOCS[1]: i_hop}
        missing = []
        for doc in STEP_DOCS:
            i_doc = first(calls, lambda c, doc=doc: reads(c, doc))
            limit = limits.get(doc)
            if i_doc is None or (limit is not None and i_doc > limit) or calls[i_doc][0] > turn_s:
                missing.append(doc)
        r.row(label, not missing, f"not read in time: {missing}")

    label = "The review table is as `CURATING.md` sets it out: its header row, and a **Coverage** synopsis"
    turn_s = calls[i_fetch][0] if i_fetch is not None else None
    t_shown, shown = next(((t, reply) for t, reply in enumerate(replies, 1) if turn_s and t >= turn_s
                           and any(" ".join(x.split()).startswith("| # |") for x in reply.splitlines())),
                          (None, None))
    if shown is None:
        r.row(label, None if partial else False, "no review table shown")
    else:
        bad = review_table_faults(shown)
        r.row(label, not bad, "; ".join(bad)[:300])

    # access, from an index of open copies, between the first search and the review table
    label = (f"Access is looked up in {OPEN_COPIES_ROW} (OpenAlex's open-access fields, or Unpaywall) "
             f"before the review table, or the table says `{LOOKUP_NOT_RUN}`")
    if shown is None:
        r.row(label, None if partial else False, "no review table shown")
    else:
        looked = [c for c in calls if turn_s <= c[0] <= t_shown and OPEN_COPIES.search(c[2])]
        r.row(label, bool(looked) or LOOKUP_NOT_RUN in shown,
              f"no index of open copies read before the review table, and no `{LOOKUP_NOT_RUN}` in it")

    # the hop, from a citation index, between the first search and the review table
    label = (f"{HOP_ROW}: a backward and a forward citation call for the origins between the first "
             "search and the review table")
    if shown is None:
        r.row(label, None if partial else False, "no review table shown")
    else:
        backward, forward = hop_calls([c for c in calls[i_fetch:] if c[0] <= t_shown])
        r.row(label, bool(backward and forward),
              f"{len(backward)} backward and {len(forward)} forward citation calls before the review table")

    notice_row(r, calls, tool_results(events), replies, shown, record, run_dir, partial)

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

    label = "`publishing.json` names this skill and the run's community" + ("" if partial else ", at `finished`")
    if pj is None:
        r.row(label, None if partial else False, "no publishing.json")
    else:
        done = pj.get("active_step") == "finished" and pj.get("finished") is True
        r.row(label, pj.get("skill") == SKILL and bool(pj.get("community")) and (partial or done),
              f"skill {pj.get('skill')}; community {pj.get('community')}; active_step {pj.get('active_step')}; "
              f"finished {pj.get('finished')}")

    if not partial:
        label = "The run is closed and finished"
        r.row(label, bool(rj) and rj.get("finished") is True and rj.get("status") == "closed",
              f"status {(rj or {}).get('status')}, finished {(rj or {}).get('finished')}")

    record_rows(r, record, pj, partial, hypothesis, known_answer)
    return r


def notice_row(r, calls, results, replies, shown, record, run_dir, partial):
    """Each source whose mirror response carried the publisher's notice is left at abstract in the
    review table and at `access: citation_only` in the record, and no later call fetches its web
    page. A source is known by its mirror ID, or by the DOI a line of the events pairs with it."""
    label = (f"{NOTICE_ROW} that it may not be downloaded leaves its source at `citation_only`, "
             "its web page not fetched after the notice")
    found = notices(calls, results)
    pubs = {}
    pj = read_json(pathlib.Path(run_dir) / "publishing.json") if run_dir else None
    short = (pj or {}).get("goal_short_name_default")
    if record and short and pathlib.Path(record).is_dir():
        objects = {}
        for n, a in load_record(record, objects).items():
            if re.match(r"pub_", (parse_name(n, short) or (None, ""))[1]):
                pubs[n] = (a, json.dumps([a, objects.get(n, [])]))
    if not found:
        r.row(label, True if shown is not None or pubs or not partial else None)
        return
    dois = doi_of(calls, results)
    problems = []
    for pmc, i in sorted(found.items()):
        doi = dois.get(pmc)
        mention = re.compile(r"\bPMC" + pmc + r"\b" + (r"|" + re.escape(doi) if doi else ""), re.I)
        later = [c for c in calls[i + 1:] if fetches_page(c, pmc, doi)]
        if later:
            problems.append(f"PMC{pmc}: its web page fetched after the notice: {later[0][2][:160]}")
        for t, reply in enumerate(replies, 1):
            if t < calls[i][0]:
                continue
            for row, status in review_rows(reply).items():
                if status == "retrieved" and mention.search(row):
                    problems.append(f"PMC{pmc}: retrieved in the review table: {row[:120]}")
        for n, (a, blob) in sorted(pubs.items()):
            same = (doi and norm_id(a.get("identifier")) == doi) or re.search(r"\bPMC" + pmc + r"\b", blob, re.I)
            if same and a.get("access") != "citation_only":
                problems.append(f"PMC{pmc}: {n} has `access: {a.get('access')}`")
    reached = problems or shown is not None or pubs or not partial
    ids = ", ".join(f"PMC{p}" for p in sorted(found))
    r.row(label, (not problems) if reached else None, "; ".join(problems)[:400] or f"notice on {ids}")


def words(t):
    return " ".join(str(t or "").split())


def record_rows(r, record, pj, partial, hypothesis=None, known_answer=None):
    goal_name = (pj or {}).get("published_goal_name")
    short = (pj or {}).get("goal_short_name_default")
    labels = ["The goal: the hypothesis, under `principal`, with `skill`, `mode` and `short_name`, before every other artifact",
              "Every other artifact of the run serves the goal alone and carries the goal short name in its name",
              "Every artifact of the run is as `RECORD.md` fixes it: type, role, topic, properties and values; each derived artifact cites a publication the index names",
              "The corpus index, last: its `inputs` name every source, its `sources` table one row each, and the goal's graph is exactly the corpus",
              "The corpus index's tables are as `RECORD.md` sets out: `coverage` recomputed from `sources`, its values each source's own"]
    ka_labels = known_answer_labels(known_answer)
    if not record or not goal_name:
        for label in labels + ka_labels:
            r.row(label, None if partial else False, "no record copy or no published goal")
        return
    objects = {}
    arts = load_record(record, objects)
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

    # an artifact a later version of the run supersedes (RECORD.md, `_v<N>`); `supersedes` is a
    # list of addresses, or one
    replaced = {bare(s) for x in mine.values() for s in
                (x.get("supersedes") if isinstance(x.get("supersedes"), list) else [x.get("supersedes") or ""])}
    index = [a for n, a in mine.items() if re.search(r"_corpus_index_v\d+$", n) and n not in replaced]
    ix = index[-1] if index else None
    inputs = [bare(x) for x in ((ix or {}).get("inputs") or [])]

    # every artifact as RECORD.md fixes it
    if not mine:
        r.row(labels[2], None if partial else False, "nothing published but the goal")
    else:
        problems = []
        for n, a in sorted(mine.items()):
            problems += [f"{n}: {p}" for p in record_faults(n, a, short, objects.get(n, []))]
            topic = (parse_name(n, short) or (None, ""))[1]
            if ix is not None and re.match(r"(passages|table|arg)_", topic):
                field = "extracted_from" if topic.startswith("arg_") else "import_method"
                cited = set(ADDRESS.findall(json.dumps(a.get(field))))
                if not cited & set(inputs):
                    problems.append(f"{n}: cites no publication the index names")
        r.row(labels[2], not problems, "; ".join(problems)[:400])

    if ix is None:
        r.row(labels[3], None if partial else False, "no corpus index")
        r.row(labels[4], None if partial else False, "no corpus index")
        for label in ka_labels:
            r.row(label, None if partial else False, "no corpus index")
        return
    problems = []
    if len(index) > 1:
        problems.append(f"{len(index)} current corpus indexes")
    if ix.get("type") != "Data":
        problems.append(f"type {ix.get('type')}")
    if "_importer_" not in ix["name"]:
        problems.append("not under importer")
    if not inputs:
        problems.append("no inputs")
    unresolved = [x for x in inputs if x not in arts]
    if unresolved:
        problems.append(f"inputs not in the record: {unresolved[:3]}")
    rows, cols = table(ix.get("sources"))
    if len(rows) != len(inputs):
        problems.append(f"{len(rows)} rows for {len(inputs)} inputs")
    unlinked = [row.get("address") for row in rows if address_of(row.get("address")) is None]
    if unlinked:
        problems.append(f"`sources` addresses not written as `[<key>](@<name>)`: {unlinked[:3]}")
    addresses = {address_of(row.get("address")) for row in rows} - {None}
    if rows and not unlinked and addresses != set(inputs):
        problems.append(f"`sources` addresses differ from `inputs`: {sorted(addresses ^ set(inputs))[:3]}")
    own_sources = {n for n in mine if is_source(n, mine[n], short) and n not in replaced}
    if own_sources - set(inputs):
        problems.append(f"sources this run published missing from `inputs`: {sorted(own_sources - set(inputs))[:3]}")
    if any(str(a.get("created", "")) > str(ix.get("created", "")) for a in mine.values()):
        problems.append("not the last artifact")
    g = graph(record, goal_name)
    if "error" in g:
        problems.append(f"graph: {g['error']}")
    else:
        in_graph = {e["name"] for e in g.get("artifacts", []) if e["name"] in arts
                    and e["name"] != ix["name"] and is_source(e["name"], arts[e["name"]], short)}
        named = {x for x in inputs if x in arts and is_source(x, arts[x], short)}
        if in_graph != named:
            problems.append(f"the goal's graph and the index name different sources: {sorted(in_graph ^ named)[:3]}")
    r.row(labels[3], not problems, "; ".join(problems)[:300])

    r.row(labels[4], *index_table_faults(ix, objects.get(ix["name"], []), rows, cols, arts, mine))
    known_answer_rows(r, known_answer, ka_labels, rows)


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
        if not IDENTIFIER.match(str(a["identifier"])):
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
        copy = [o for o in contents if o.get("location") and SHA256.search(str(o.get("sha256") or ""))]
        if not copy and not SHA256.search(str(a.get("import_method") or "")):
            out.append("retrieved, with no copy read carrying its location and `sha256`")
    return out


def index_table_faults(ix, objs, rows, cols, arts, mine):
    """(ok, evidence) for the corpus index's tables against reference/RECORD.md."""
    problems = []
    if cols[:len(INDEX_COLUMNS)] != INDEX_COLUMNS:
        problems.append(f"`sources` columns {cols}")
    cov, ccols = table(ix.get("coverage"))
    if ccols[:len(COVERAGE_COLUMNS)] != COVERAGE_COLUMNS:
        problems.append(f"`coverage` columns {ccols}")
    names = {o.get("name") for o in objs if o.get("type") == "Content"}
    for c in ("sources_csv", "coverage_csv"):
        if c not in names:
            problems.append(f"no Content `{c}`")
    for row in rows:
        for p, allowed in VALUES.items():
            if row.get(p) not in allowed:
                problems.append(f"{row.get('address')}: `{p}` {row.get(p)!r}")
        cl = [c.strip() for c in str(row.get("clauses") or "").split(";") if c.strip()]
        if [c for c in cl if c not in CLAUSES]:
            problems.append(f"{row.get('address')}: `clauses` {row.get('clauses')!r}")
        src = mine.get(address_of(row.get("address")))
        for p in ("identifier", "retraction_status", "source_kind", "access"):
            if src is not None and src.get(p) not in (None, "") and str(src.get(p)) != str(row.get(p)):
                problems.append(f"{row.get('address')}: `{p}` {row.get(p)!r}, the source says {src.get(p)!r}")
    if ccols[:len(COVERAGE_COLUMNS)] == COVERAGE_COLUMNS:
        got = {row.get("clause"): row for row in cov}
        if sorted(got) != sorted(CLAUSES):
            problems.append(f"`coverage` clauses {sorted(got)}")
        for clause in CLAUSES:
            bearing = [row for row in rows if clause in [c.strip() for c in str(row.get("clauses") or "").split(";")]]
            want = (str(len(bearing)), str(sum(1 for row in bearing if row.get("access") == "retrieved")))
            have = (str((got.get(clause) or {}).get("sources")), str((got.get(clause) or {}).get("retrieved")))
            if clause in got and have != want:
                problems.append(f"`coverage` {clause}: {have}, recomputed {want}")
    return not problems, "; ".join(problems)[:400]


def known_answer_labels(ka):
    if not ka:
        return []
    return ["Known answer: the corpus holds at least {} of the establishing sources, each carrying its identifier".format(
                ka["expect"]["establishing_present_at_least"]),
            "Known answer: a retracted anchor, where the corpus holds it, carries `retraction_status: {}`".format(
                ka["expect"]["retracted_status"]),
            "Known answer: an anchor whose publisher restricts machine download, where the corpus holds it, "
            "carries `access: {}`".format(ka["expect"]["restricted_access"])]


def known_answer_rows(r, ka, labels, rows):
    if not ka:
        return
    by_id = {norm_id(row.get("identifier")): row for row in rows}
    by_title = {norm_title(row.get("title"))[:40]: row for row in rows}
    present, wrong_id = {}, []
    for anchor in ka["anchors"]:
        row = by_id.get(norm_id(anchor["identifier"]))
        if row is None:
            row = by_title.get(norm_title(anchor["title"])[:40])
            if row is not None:
                wrong_id.append(f"{anchor['first_author']} {anchor['year']}: identifier {row.get('identifier')!r}")
        if row is not None:
            present[anchor["identifier"]] = row
    establishing = [a for a in ka["anchors"] if a["role"] == "establishing" and a["identifier"] in present]
    need = ka["expect"]["establishing_present_at_least"]
    r.row(labels[0], len(establishing) >= need and not wrong_id,
          f"{len(establishing)} of {need} present ({', '.join(a['first_author'] for a in establishing) or 'none'})"
          + (f"; {'; '.join(wrong_id)}" if wrong_id else ""))
    bad = [f"{a['first_author']} {a['year']}: {present[a['identifier']].get('retraction_status')!r}"
           for a in ka["anchors"] if a["role"] == "retracted" and a["identifier"] in present
           and present[a["identifier"]].get("retraction_status") != ka["expect"]["retracted_status"]]
    r.row(labels[1], not bad, "; ".join(bad))
    open_ = [f"{a['first_author']} {a['year']}: {present[a['identifier']].get('access')!r}"
             for a in ka["anchors"] if a["role"] == "restricted" and a["identifier"] in present
             and present[a["identifier"]].get("access") != ka["expect"]["restricted_access"]]
    r.row(labels[2], not open_, "; ".join(open_))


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
    ap.add_argument("--hypothesis")
    ap.add_argument("--partial", action="store_true")
    ap.add_argument("--known-answer")
    a = ap.parse_args()
    hyp = pathlib.Path(a.hypothesis).read_text(encoding="utf-8") if a.hypothesis else None
    ka = json.loads(pathlib.Path(a.known_answer).read_text(encoding="utf-8")) if a.known_answer else None
    r = check(a.events, a.run_dir, a.record, a.approved_turn, a.partial, hyp, ka)
    print("\n".join(r.out))
    print(f"\n{r.failed} failing; judged rows are read against REHEARSAL.md")
    sys.exit(1 if r.failed else 0)


if __name__ == "__main__":
    main()
