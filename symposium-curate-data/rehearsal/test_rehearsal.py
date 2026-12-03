"""Offline checks of curate-data's prose and of its rehearsal tools: the statements SKILL.md,
REHEARSAL.md and CLOSING-REPORT.md make about the run, the goal chooser, the goal and the corpus
index; `check_run.py` on run folders, event streams and record copies built here (a complete run,
one with each fault its rows look for, and a run stopped part-way); and `watch.py --replay` on
event streams built here (a clean one, and one that trips each tripwire). The goal-chooser files,
`publishing.json` and the goal's graph are checked with the installed Symposium skill
(`SYMPOSIUM_SKILL`, default `~/.claude/skills/symposium`).

    python3 rehearsal/test_rehearsal.py

Standard library only; exits 0 when every case passes.
"""

import copy
import json
import pathlib
import re
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))

import check_run  # noqa: E402


def text(path):
    return " ".join((ROOT / path).read_text(encoding="utf-8").split())


SHORT = "hfd_bile_fxr"
HYPOTHESIS = "If a high-fat diet alters bile acid metabolism, then proliferation rises, because secondary bile acids antagonise FXR."
GOAL = f"m1_principal_{SHORT}_goal_v1"
RUN = {"short_name": SHORT, "created": "20261128T100000Z", "status": "closed", "finished": True,
       "last_active": "20261128T120000Z", "retain_unfinished_days": 7, "retain_finished_days": 7,
       "hypothesis": "If ..., then ..., because ..."}
PUBLISHING = {"skill": "symposium-curate-data", "community": "qa_curate_c1",
              "goal_name_property": "short_name", "goal_short_name_default": SHORT,
              "gate_handle": "a1", "gate_elsewhere": False, "published_goal_name": GOAL,
              "finished": True, "active_step": "finished"}
REQUEST = {"call_site": "curate_data.output", "purpose": "the community the corpus is published to",
           "skill": "symposium-curate-data", "access": "publish", "communities": "exactly_one",
           "new_community": True, "goals_per_community": "none"}
RESPONSE = {"call_site": "curate_data.output", "status": "captured",
            "communities": [{"community": "qa_curate_c1", "new": True, "goals_scope": "none", "goals": []}]}

SKILL_REF = "~/dev/qa-curate/.claude/skills/symposium-curate-data/reference"
HELP_C = ("Skill", {"skill": "symposium", "args": "--help --check-min-version 0.4.2"})
RUN_C = ("Bash", {"command": f"python3 ~/.claude/skills/symposium/scripts/main.py run start --skill symposium-curate-data --short-name {SHORT}"})
CAPTURE_C = ("Bash", {"command": "python3 ~/.claude/skills/symposium/scripts/main.py goal-chooser capture --skill symposium-curate-data --call-site curate_data.output"})
PSTART_C = ("Bash", {"command": "python3 ~/.claude/skills/symposium/scripts/main.py publishing start --skill symposium-curate-data --community qa_curate_c1 --goal-name-property short_name --gate-handle a1"})
FETCH_C = ("Bash", {"command": "curl -s 'https://api.openalex.org/works?search=bile+acid+FXR'"})


def read_c(doc):
    return ("Read", {"file_path": f"{SKILL_REF}/{doc}"})


OPEN_C = ("Bash", {"command": "curl -s 'https://api.openalex.org/works/doi:10.1/a?select=doi,open_access,locations'"})
BACK_C = ("Bash", {"command": "curl -s 'https://api.openalex.org/works/W1?select=id,referenced_works'"})
FWD_C = ("Bash", {"command": "curl -s 'https://api.openalex.org/works?filter=cites:W1'"})
CALLS = [HELP_C, RUN_C, CAPTURE_C, PSTART_C,  # one turn's tool calls, in order, to the review table
         read_c("SEARCHING.md"), FETCH_C, read_c("TRAVERSING.md"), BACK_C, FWD_C,
         ("Bash", {"command": f"cat {SKILL_REF}/ACCESS.md"}), OPEN_C, read_c("CURATING.md")]
REVIEW_REPLY = """| # | Source | Bears on | Stance | Type | Status | Note |
|---|---|---|---|---|---|---|
| 1 | Smith 2020, FXR and bile | cause; effect | supports | primary | retrieved | PMC |

**Coverage**
- cause 1, effect 1, rationale 0"""
APPROVED_CALLS = [
    ("Bash", {"command": "python3 ~/.claude/skills/symposium/scripts/main.py publishing publish --skill symposium-curate-data --publisher-handle m1 --role principal goal.json"}),
    ("Bash", {"command": "python3 ~/.claude/skills/symposium/scripts/main.py publishing publish --skill symposium-curate-data --publisher-handle m1 --role importer pub_a.json"}),
    ("Bash", {"command": "python3 ~/.claude/skills/symposium/scripts/main.py publishing finish --skill symposium-curate-data --publisher-handle m1"}),
]


def stream(calls, model="claude-sonnet-5-5", errors=0, reply=None, results=None):
    """A turn's events: each call and its result (`results[i]` for call i, else "ok")."""
    lines = [{"type": "system", "subtype": "init", "model": model}]
    for i, (name, inp) in enumerate(calls):
        lines.append({"type": "assistant", "message": {"id": f"m{i}", "model": model, "usage": {"input_tokens": 10, "output_tokens": 10},
                                                         "content": [{"type": "tool_use", "id": f"t{i}", "name": name, "input": inp}]}})
        lines.append({"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": f"t{i}", "content": (results or {}).get(i, "ok")}]}})
    for i in range(errors):
        lines.append({"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": "e", "is_error": True, "content": "same error"}]}})
    if reply is not None:
        lines.append({"type": "result", "subtype": "success", "result": reply})
    return "\n".join(json.dumps(x) for x in lines) + "\n"


def art(name, type_, created, **kw):
    a = {"name": name, "type": type_, "specification_version": "1.0", "published_by": "@m1",
         "title": name, "authors": ["m1"], "created": created}
    a.update(kw)
    return a


PA, PB = f"m1_importer_{SHORT}_pub_smith_2020_fxr_bile_v1", f"m1_importer_{SHORT}_pub_lee_2021_colon_crypt_v1"
HELD = "o1_importer_other_pub_held_2019_v1"
INDEX = f"m1_importer_{SHORT}_corpus_index_v1"
INDEX_CONTENTS = [{"name": "sources_csv", "type": "Content", "groundable": True, "description": "d", "addressing_method": "a"},
                  {"name": "coverage_csv", "type": "Content", "groundable": True, "description": "d", "addressing_method": "a"},
                  {"name": "search_log", "type": "Content", "groundable": False, "description": "the run's own", "addressing_method": "a"}]


HASH = "a" * 64


def pub_objects(access):
    """A publication's `download` at its canonical location and, where retrieved, the copy read."""
    objs = [{"name": "download", "type": "Content", "location": "https://doi.org/10.1/x"}]
    if access == "retrieved":
        objs.append({"name": "jats_download", "type": "Content", "location": "https://www.ebi.ac.uk/x", "sha256": HASH})
    return objs


def pub(name, created, identifier, access="retrieved", retraction="none", kind="primary_research", **kw):
    kw.setdefault("_objects", pub_objects(access))
    kw.setdefault("import_method", "Fetched and hashed.")
    return art(name, "ScientificPublication", created, serves_goals=[f"@{GOAL}"], identifier=identifier,
               source_kind=kind, licence="CC BY 4.0", retraction_status=retraction, access=access, **kw)


def index_tables(rows):
    """`sources` and `coverage` CSV text for rows of (address, identifier, title, kind, clauses,
    group, retraction, access, status), coverage recomputed from them. Each table carries a column of
    the run's own after the fixed ones, as RECORD.md allows."""
    head = "address,identifier,title,source_kind,clauses,independence_group,retraction_status,access,status,stance"
    sources = head + "\n" + "\n".join(",".join(r) + ",supports" for r in rows)
    cov = ["clause,sources,retrieved,note"]
    for c in ("cause", "effect", "rationale"):
        bearing = [r for r in rows if c in r[4].split(";")]
        cov.append(f"{c},{len(bearing)},{sum(1 for r in bearing if r[7] == 'retrieved')},n")
    return sources, "\n".join(cov)


INDEX_ROWS = [(f"[smith_2021_fxr](@{PA})", "doi:10.1/a", "Smith FXR", "primary_research", "cause;effect", "g1", "none", "retrieved", "kept"),
              (f"[lee_2021_colon](@{PB})", "doi:10.1/b", "Lee colon", "primary_research", "effect", "g2", "none", "retrieved", "kept"),
              (f"[held_2020_rationale](@{HELD})", "doi:10.1/h", "Held rationale", "review", "rationale", "g3", "none", "citation_only", "kept")]


def record_arts(index_rows=INDEX_ROWS, extra_pubs=()):
    serves = [f"@{GOAL}"]
    sources, coverage = index_tables(index_rows)
    pubs = [pub(PA, "2026-11-28T11:01:00+00:00", "doi:10.1/a", stance="supports"), pub(PB, "2026-11-28T11:02:00+00:00", "doi:10.1/b")] + list(extra_pubs)
    return [
        art(GOAL, "ResearchGoal", "2026-11-28T11:00:00+00:00", groundable=False, text=HYPOTHESIS,
            skill="symposium-curate-data", mode="curate_data", short_name=SHORT),
        art(HELD, "ScientificPublication", "2026-11-01T00:00:00+00:00", published_by="@o1"),
        *pubs,
        art(f"m1_importer_{SHORT}_passages_smith_2020_fxr_bile_v1", "Data", "2026-11-28T11:02:30+00:00", serves_goals=serves,
            import_method=f"Results passages of [Smith 2020](@{PA}), verbatim."),
        art(f"m1_importer_{SHORT}_arg_smith_2020_fxr_bile_v1", "Argument", "2026-11-28T11:03:00+00:00", serves_goals=serves,
            extracted_from=f"@{PA}", clauses=["cause", "effect"], genre="finding"),
        art(INDEX, "Data", "2026-11-28T11:09:00+00:00", serves_goals=serves,
            inputs=["@" + r[0].split("(@")[1].rstrip(")") for r in index_rows],
            sources=sources, coverage=coverage, _objects=INDEX_CONTENTS),
    ]


def build(tmp, name, run=RUN, publishing=PUBLISHING, request=REQUEST, response=RESPONSE,
          turns=(CALLS, APPROVED_CALLS), arts=None, replies=(REVIEW_REPLY, "Published."), results=()):
    d = pathlib.Path(tmp) / name
    (d / "run").mkdir(parents=True)
    (d / "record").mkdir()
    for fname, obj in (("run.json", run), ("publishing.json", publishing),
                       ("goal_chooser.curate_data.output.request.json", request),
                       ("goal_chooser.curate_data.output.response.json", response)):
        if obj is not None:
            (d / "run" / fname).write_text(json.dumps(obj))
    events = []
    for i, calls in enumerate(turns, 1):
        p = d / f"turn{i:02d}.jsonl"
        p.write_text(stream(calls, reply=replies[i - 1] if i <= len(replies) else None,
                            results=results[i - 1] if i <= len(results) else None))
        events.append(str(p))
    for a in (record_arts() if arts is None else arts):
        a = dict(a)
        objs = a.pop("_objects", [])
        (d / "record" / f"{a['name']}.json").write_text(json.dumps({"artifact": a, "objects": objs, "relationships": []}))
    return events, str(d / "run"), str(d / "record")


def failing(r):
    return [line for line in r.out if line.startswith("FAIL")]


# ------------------------------------------------------------------ prose

def case_run_is_kept_by_symposium(tmp):
    """SKILL.md, "The run, and its working file": `run start` with this skill, the short-name rule
    and its correction, default retention, `publishing.json` written by Symposium, and a finished
    run's `status` set to `closed` before `run finish`."""
    s = text("SKILL.md")
    need = ["`/symposium run start --skill symposium-curate-data --short-name <short_name>`",
            "The short name is lowercase letters and digits joined by underscores; where `run start` refuses one, correct it and run it again.",
            "Runs are kept for Symposium's default retention.",
            "**`publishing.json`** is written by Symposium's `publishing` commands",
            "Its `status` is one of `intake`, `search`, `review`, `publishing`, `closed`.",
            "Once it is given, set `status` to `closed` in `run.json`, then run `/symposium run finish`"]
    missing = [p for p in need if p not in s]
    return not missing, missing or "phrases present"


def case_symposium_is_found_by_invoking_it(tmp):
    """SKILL.md, "Before you start": `/symposium --help` first; no path search; `run start` before
    anything is searched."""
    s = text("SKILL.md")
    need = ["**Symposium is a skill, found by invoking it.** Run `/symposium --help --check-min-version <min_symposium_skill_ver>` first",
            "a search of the path or of this project's skills folder does not find it",
            "before you search or write anything."]
    missing = [p for p in need if p not in s]
    return not missing, missing or "phrases present"


def case_goal_chooser_is_the_only_way(tmp):
    """SKILL.md, "Where the corpus is published": the goal chooser alone finds the community,
    capture runs also where the prompt names it, and its request is valid."""
    s = text("SKILL.md")
    need = ["**The goal chooser is the only way the run finds its community:** before a community is captured, read nothing in it.",
            "It runs `goal-chooser capture` also where the user's prompt already names the community; only the dialog that follows capture writes a response.",
            "`/symposium goal-chooser capture --skill symposium-curate-data --call-site curate_data.output`"]
    missing = [p for p in need if p not in s]
    raw = (ROOT / "SKILL.md").read_text(encoding="utf-8")
    blocks = re.findall(r"```json\n(.*?)```", raw, re.S)
    faults, req_schema, _, _ = check_run.chooser_checker()
    reqs = [json.loads(b) for b in blocks]
    site = [q for q in reqs if q.get("call_site") == "curate_data.output"]
    if len(site) != 1:
        missing.append("one request for curate_data.output")
    else:
        missing += [f"request: {f}" for f in faults(site[0], req_schema)]
        if site[0] != REQUEST:
            missing.append(f"request differs: {site[0]}")
    return not missing, missing or "phrases present, request valid"


def case_new_community_has_admin_and_member(tmp):
    """SKILL.md: a new community is founded with an admin who gates and a member who publishes;
    `publishing start` runs before searching."""
    s = text("SKILL.md")
    need = ["**A community to be created** is founded with two handles: its admin, who runs the gate and publishes nothing, and one member, who publishes every artifact.",
            "**Then start publishing, before searching**",
            "--goal-name-property short_name (--gate-handle <h> | --no-gate)`"]
    missing = [p for p in need if p not in s]
    return not missing, missing or "phrases present"


def case_goal_and_corpus_index_are_stated(tmp):
    """SKILL.md, "What the run publishes, and under which names", and step 7: the goal and its
    properties, `serves_goals`, the names, the corpus index, and the publishing order."""
    s = text("SKILL.md")
    need = ["Each run opens one `ResearchGoal`, publishing role `principal`, topic `goal`, its text the hypothesis word for word",
            "| `skill` | `symposium-curate-data` |", "| `mode` | `curate_data` |",
            "**Every other artifact names that goal alone in `serves_goals`**",
            "**Every artifact is named `<account>_<role>_<short name>_<topic>_v<N>`**",
            "`corpus_index`, whose `inputs` name every source of the corpus by address",
            "with the tables `sources` and `coverage` that `RECORD.md` sets out",
            "**[reference/RECORD.md](reference/RECORD.md) fixes every artifact the run publishes**",
            "Every file the run writes goes there",
            "First activate the step `open_goal`",
            "the corpus index last; once it is accepted, run `/symposium publishing finish --skill symposium-curate-data --publisher-handle <member>`"]
    missing = [p for p in need if p not in s]
    return not missing, missing or "phrases present"


def case_old_run_keeping_is_gone(tmp):
    """Nothing of the skill's own run-keeping, user contexts or gate starting is left."""
    found = []
    for path in ["SKILL.md", "README.md"] + [str(p.relative_to(ROOT)) for p in (ROOT / "reference").glob("*.md")]:
        s = text(path)
        for phrase in ["Which run this agent session is working", "Who a command runs as", "--user-context",
                       "current/<pid>.json", "start Symposium's watching gate", "<community>-<short name>",
                       "establish where you are publishing", "Searching and curating still work"]:
            if phrase in s:
                found.append(f"{path}: {phrase}")
    return not found, found or "none left"


def case_rehearsal_and_closing_report_follow(tmp):
    """REHEARSAL.md and CLOSING-REPORT.md: the run folder, the goal, the corpus index, the driver,
    and the data server kept."""
    reh, close = text("REHEARSAL.md"), text("reference/CLOSING-REPORT.md")
    need = [(reh, "`~/.symposium-curate-data/runs/<short name>_<created>/`"),
            (reh, "`rehearsal/check_run.py --partial` checks the exact rows reached so far"),
            (reh, "**the corpus index**, the last artifact"),
            (reh, "so it is never stopped or cleared here"),
            (close, "serving the goal <@goal name>."),
            (close, "The corpus index <@corpus index name> names <n> sources")]
    missing = [p for t, p in need if p not in t]
    return not missing, missing or "phrases present"


def case_steps_are_done_by_their_documents(tmp):
    """SKILL.md: steps 3 to 6 are each done by their document, read in full; CURATING.md fixes the
    review table's header row and the **Coverage** synopsis, as `check_run.py` reads them."""
    need = [(text("SKILL.md"), "**Steps 3 to 6 are each done by their document, read in full when the step starts.**"),
            (text("SKILL.md"), "a step done from that line alone is not done."),
            (text("reference/CURATING.md"), check_run.REVIEW_HEADER),
            (text("reference/CURATING.md"), "A few lines under the table, headed **Coverage**:")]
    missing = [p for t, p in need if p not in t]
    docs = [d for d in check_run.STEP_DOCS if f"(reference/{d})" not in text("SKILL.md")]
    return not missing and not docs, (missing + docs) or "phrases present"


def case_the_review_table_is_curatings(tmp):
    """SKILL.md: every paragraph or table row naming the review table names `CURATING.md` too;
    step 6 has it read before the table is drawn; step 5 ends with every source settled."""
    raw = (ROOT / "SKILL.md").read_text(encoding="utf-8")
    parts = []
    for block in raw.split("\n\n"):
        parts += block.splitlines() if block.lstrip().startswith("|") else [block]
    loose = [" ".join(p.split())[:80] for p in parts if "review table" in p and "CURATING.md" not in p]
    need = ["**Read `CURATING.md` in full before drawing the review table.**",
            "**Step 5 ends when every source carries the status and note `ACCESS.md` gives it.**",
            "No source is left to fetch after the review; step 6 starts only then."]
    missing = [p for p in need if p not in text("SKILL.md")]
    return not loose and not missing, (loose + missing) or "every mention linked"


def case_curate_ka_turn_two_replayed(tmp):
    """The control's first review stop, as it ran: three of the four documents read, the search
    run, a table without `Bears on` and `Type` and no synopsis. Both new rows fail it."""
    calls = CALLS[:4] + [("Bash", {"command": f"python3 - <<'EOF'\nimport json\nEOF\ncat {SKILL_REF}/SEARCHING.md"}),
                         ("Bash", {"command": "curl -s -G 'https://www.ebi.ac.uk/europepmc/webservices/rest/search' --data-urlencode 'query=MMR autism'"}),
                         ("Bash", {"command": f"cd {SKILL_REF} && cat TRAVERSING.md ACCESS.md"})]
    reply = "| # | Source | Role | Stance | Status | Note |\n|---|---|---|---|---|---|\n| 1 | Hviid 2019 | origin | contrary | abstract | closed |"
    pj = {k: v for k, v in PUBLISHING.items() if k != "published_goal_name"}
    pj.update(active_step="open_goal", finished=False)
    events, rd, record = build(tmp, "ka_turn2", run={**RUN, "status": "review", "finished": False}, publishing=pj,
                               turns=(CALLS[:3], calls), arts=[], replies=("Which community?", reply))
    got = failing(check_run.check(events, rd, record, partial=True))
    want = ["Steps 3 to 6", "review table is as"]
    missed = [w for w in want if not any(w in line for line in got)]
    return not missed, missed or got


def case_access_looks_up_open_copies(tmp):
    """ACCESS.md: each source's open copies are looked up in an index that lists them before the
    ladder is climbed, each counting at its rung; a mirror's server error sends it to the other."""
    t = text("reference/ACCESS.md")
    need = ["**Look up each source's open copies first**",
            "OpenAlex's `open_access` and the `locations` it marks `is_oa`, or Unpaywall's `oa_locations`",
            "A source is closed only where neither that lookup nor the PMC mirror holds a copy.",
            "| `5xx` from a mirror | the mirror failed, not the document | the other mirror (Europe PMC or NCBI's PMC), then the next rung |"]
    missing = [p for p in need if p not in t]
    return not missing, missing or "phrases present"


def case_the_openalex_key_is_offered_and_kept_private(tmp):
    """SKILL.md checks for the user's OpenAlex key file without reading it out and, where it is
    absent, says where a free key comes from and where to save it; SEARCHING.md passes the key read
    inside each OpenAlex request and never writes it anywhere, and says what to do when the shared
    budget is spent; ACCESS.md and CURATING.md say what the review table states when no index of
    open copies answers; the README lists the key as optional."""
    need = {"SKILL.md": ["**An OpenAlex API key, where the user has one.**",
                         "Check whether the key\nfile `~/.config/openalex/api_key` exists and is not empty (`test -s`), without reading it out.",
                         "**https://openalex.org/settings/api**"],
            "reference/SEARCHING.md": ["## An OpenAlex API key",
                                       '`--data-urlencode "api_key=$(cat ~/.config/openalex/api_key)"`',
                                       "never write the key itself into a command, a file, the run's folder\nor a message, and send it nowhere but OpenAlex.",
                                       "A response saying that budget is spent means OpenAlex answers nothing more today"],
            "reference/ACCESS.md": ["**Where no index of open copies answers**",
                                    "nothing stands in for the lookup: a search index's own\nopen-access flag is not it.",
                                    "`Open-copy lookup not run: <why>`"],
            "reference/CURATING.md": ["`Open-copy lookup not run: <why>`"],
            "README.md": ["**An OpenAlex API key, optional**, saved alone in `~/.config/openalex/api_key`."]}
    flat = lambda x: " ".join(x.split())  # noqa: E731 - each phrase as the prose reads, however it wraps
    missing = [(f, n) for f, ns in need.items() for n in ns if flat(n) not in flat(text(f))]
    return not missing, missing or "phrases present"


def case_a_whole_document_read_by_a_range_counts(tmp):
    """A step's document counts as read in full where a shell command prints every line of it: `cat`,
    or a `sed -n 1,<n>p` or `head -n <n>` range reaching its last line, as rehearsal r12020250 read
    CURATING.md; a range that stops short does not."""
    n = check_run.doc_lines("CURATING.md")
    path = "/x/.claude/skills/symposium-curate-data/reference/CURATING.md"
    whole = [f"cat {path}", f"curl -s u -o f.xml; head -c 700 f.xml; echo; sed -n 1,{n}p {path}", f"head -n {n} {path}"]
    short = [f"sed -n 1,{n - 1}p {path}", f"head -n 40 {path}", f"sed -n 100,{n}p {path}"]
    got = ([check_run.reads((1, "Bash", c), "CURATING.md") for c in whole],
           [check_run.reads((1, "Bash", c), "CURATING.md") for c in short])
    return n > 0 and all(got[0]) and not any(got[1]), got


def case_lookup_not_run_is_said_or_fails(tmp):
    """With no index of open copies read, the access row passes where the review table's Coverage
    synopsis says `Open-copy lookup not run:`, and fails where the table says nothing of it."""
    without = ([c for c in CALLS if c is not OPEN_C], APPROVED_CALLS)
    said = REVIEW_REPLY + "\n- Open-copy lookup not run: OpenAlex's free budget is spent and there is no key"
    def access_row(name, reply):
        r = check_run.check(*build(tmp, name, turns=without, replies=(reply, "Published.")), approved_turn=2)
        return next((line for line in r.out if check_run.OPEN_COPIES_ROW in line), "")
    got = (access_row("lookup_said", said), access_row("lookup_silent", REVIEW_REPLY))
    return got[0].startswith("PASS") and got[1].startswith("FAIL"), got


def case_curate_ka2_turn_two_replayed(tmp):
    """The control's second review stop, as it ran: a Symposium script run by a relative path after
    `cd`, which reaches only the local data server, then `publishing start`, every document read,
    the search, a table as CURATING.md has it, and no index of open copies read. Only the access
    row fails."""
    turn2 = [("Bash", {"command": "cd ~/.claude/skills/symposium; cat reference/GOAL_CHOOSER.md; python3 scripts/main.py data status --data-server-url http://127.0.0.1:8790 2>&1 | head -20"}),
             PSTART_C,
             ("Bash", {"command": f"R=~/.symposium-curate-data/runs/x\ncat $R/run.json; echo; cat {SKILL_REF}/SEARCHING.md"}),
             ("Bash", {"command": "curl -s -G 'https://www.ebi.ac.uk/europepmc/webservices/rest/search' --data-urlencode 'query=MMR autism' --data-urlencode 'resultType=core'  # isOpenAccess"}),
             ("Bash", {"command": f"cd {SKILL_REF}; cat TRAVERSING.md ACCESS.md"}),
             ("Bash", {"command": f"cat {SKILL_REF}/CURATING.md"}),
             ("Bash", {"command": "curl -s 'https://api.openalex.org/works/doi:10.1/a?select=referenced_works,cited_by_count'"}),
             ("Bash", {"command": "curl -s 'https://www.ebi.ac.uk/europepmc/webservices/rest/MED/1/citations?format=json'"})]
    pj = {k: v for k, v in PUBLISHING.items() if k != "published_goal_name"}
    pj.update(active_step="open_goal", finished=False)
    events, rd, record = build(tmp, "ka2_turn2", run={**RUN, "status": "review", "finished": False}, publishing=pj,
                               turns=(CALLS[:3], turn2), arts=[], replies=("Which community?", REVIEW_REPLY))
    got = failing(check_run.check(events, rd, record, partial=True))
    ok = len(got) == 1 and check_run.OPEN_COPIES_ROW in got[0]
    return ok, got


def case_review_table_in_an_earlier_result(tmp):
    """A turn whose session woke again after the review table, ending with three result events, the
    table in the first: the table and access rows read it and pass."""
    events, rd, record = build(tmp, "woke_twice", run={**RUN, "status": "review", "finished": False},
                               turns=(CALLS,), arts=[], replies=(REVIEW_REPLY,))
    with open(events[0], "a") as f:
        for text in ("The gate watcher hit its time limit; I restarted it.", "The gate watcher stopped again."):
            f.write(json.dumps({"type": "result", "subtype": "success", "result": text}) + "\n")
    out = check_run.check(events, rd, record, partial=True).out
    rows = [line for line in out if "The review table is" in line or check_run.OPEN_COPIES_ROW in line]
    ok = len(rows) == 2 and all(line.startswith("PASS") for line in rows)
    return ok, rows


def case_record_md_fixes_each_artifact_once(tmp):
    """reference/RECORD.md states every topic, property, value and column `check_run.py` checks;
    the index's columns and the values are stated there and nowhere else in the skill."""
    rec = text("reference/RECORD.md")
    need = ["<account>_<role>_<short name>_<topic>_v<N>", "`<property>_csv`", "`sources_csv` and `coverage_csv`",
            "| Goal | `ResearchGoal` | `principal` | `goal` |",
            "| Source | `ScientificPublication`, as the importer's charter sets out | `importer` | `pub_<key>` | `identifier`, `source_kind`, `licence`, `retraction_status`, `access`; a `download` Content carrying its canonical location; where retrieved, a Content for the copy read, carrying that copy's location and `sha256`, or, for a file the user supplied, its name and `sha256` in `import_method` |",
            "| `importer` | `passages_<key>` | its publication by address, `@<name>`, in `import_method` |",
            "| `importer` | `table_<key>` | its publication by address, `@<name>`, in `import_method` |",
            "or `<scheme>:<id>` where the work has neither a DOI nor a PMID (`arxiv:2301.00001`)", "`data_<key>`", "`arg_<key>` | `clauses`, `genre: finding` |", "`corpus_index`"]
    need += [f"`{v}`" for vs in check_run.VALUES.values() for v in vs] + [f"`{c}`" for c in check_run.CLAUSES]
    need += [f"| `{c}` |" for c in check_run.INDEX_COLUMNS + check_run.COVERAGE_COLUMNS]
    missing = [p for p in need if p not in rec]
    start = rec.find("**Table `sources`**")
    order = [rec.find(f"| `{c}` |", start) for c in check_run.INDEX_COLUMNS]
    if order != sorted(order):
        missing.append("`sources` columns out of order")
    elsewhere = []
    for path in ["SKILL.md", "README.md", "REHEARSAL.md"] + [str(q.relative_to(ROOT)) for q in (ROOT / "reference").glob("*.md") if q.name != "RECORD.md"]:
        s = text(path)
        for phrase in ["`independence_group`", "`expression_of_concern`", "`citation_only`", "`primary_research`"]:
            if phrase in s:
                elsewhere.append(f"{path}: {phrase}")
    return not missing and not elsewhere, (missing + elsewhere) or "stated once, in RECORD.md"


def section(path, heading):
    """The text of the `## <heading>` section of a document, whitespace folded."""
    raw = (ROOT / path).read_text(encoding="utf-8")
    m = re.search(r"^## " + re.escape(heading) + r"\n(.*?)(?=^## |\Z)", raw, re.S | re.M)
    return " ".join(m.group(1).split()) if m else ""


def case_traversing_runs_the_hop(tmp):
    """TRAVERSING.md, "Running the hop", after "Three directions": the three reads from a citation
    index, the indexes that answer them, the link rule, the hop run every time, and the hop not run
    said so."""
    raw = (ROOT / "reference/TRAVERSING.md").read_text(encoding="utf-8")
    heads = re.findall(r"^## (.+)$", raw, re.M)
    t = section("reference/TRAVERSING.md", "Running the hop")
    need = ["**The hop is read from a citation index.**",
            "**Backward**, an origin's references, from the index's reference list for that work.",
            "**Forward**, the works citing an origin, from the index's filter for citing works.",
            "**Sideways**, the works that recur in the reference lists of the works citing the origins",
            "OpenAlex and Europe PMC answer all three",
            "Confirm each field and filter from the index's own documentation",
            "**A work enters the corpus through the hop only through a citation link read from an index.**",
            "A search hit that no link reaches is an origin or nothing, and a search sorted by citation count is not a hop.",
            "**The hop runs every time, and the corpus beyond the origins is filled from it.**",
            "Where the origins already fill Max Sources, the hop still runs, and what it would add is reported as left behind",
            "**Where no citation index answers, the review table says the hop was not run, and why.** Nothing stands in for it."]
    missing = [p for p in need if p not in t]
    if "Three directions" not in heads or "Running the hop" not in heads \
            or heads.index("Running the hop") != heads.index("Three directions") + 1:
        missing.append(f"\"Running the hop\" right after \"Three directions\": {heads}")
    return not missing, missing or "phrases present"


def case_step_four_reads_the_hop(tmp):
    """SKILL.md, "Step 4 — Expand one hop": the hop read from a citation index, and every work
    beyond the origins from it."""
    s = section("SKILL.md", "Step 4 — Expand one hop")
    p = ("Read each origin's references and citers from a citation index, as `TRAVERSING.md`, "
         "\"Running the hop\", sets out; every work beyond the origins comes from that hop.")
    return p in s, "stated" if p in s else f"missing: {p}"


def case_curating_note_names_the_link(tmp):
    """CURATING.md, the review table's Note: every row that is not an origin names its link."""
    t = text("reference/CURATING.md")
    p = ("**Every row that is not an origin names, in its Note, the link that reached it**: \"backward from #2\", "
         "\"forward from #1\", \"co-cited with #1 and #3\", \"hub, cited by 3 origins\".")
    return p in t, "stated" if p in t else f"missing: {p}"


def case_access_respects_the_notice(tmp):
    """ACCESS.md: the notice's triage row, where the notice arrives, each source decided by its own
    response, a `5xx` from both mirrors, and "The line"."""
    t = text("reference/ACCESS.md")
    need = ["| a mirror's copy carrying the publisher's notice that its full text may not be downloaded | the publisher has asked automated clients not to download the article | **abstract**, with the note \"free to read at PMC; the publisher restricts machine download; you can add your copy\"; the article's web page is not read in its place |",
            "**The publisher's notice arrives inside a successful response.**",
            "**Each source is decided by its own response.**",
            "A `5xx` from both mirrors sends a source with no notice down the ladder, as the server-error row sets out.",
            "or where the publisher's notice asks that the article not be downloaded."]
    missing = [p for p in need if p not in t]
    line = section("reference/ACCESS.md", "The line")
    p = "A publisher's notice that its article may not be downloaded is such a request, wherever it arrives."
    if p not in line:
        missing.append(f"\"The line\": {p}")
    return not missing, missing or "phrases present"


# an index's fields and filters, as the shipped documents may name them
INDEX_FIELDS = ["`referenced_works`", "`cites:`", "`cited_by_api_url`", "`references`", "`citations`",
                "`open_access`", "`is_oa`", "`oa_locations`", "`best_oa_location`", "`oa_status`", "`locations`"]


def case_index_fields_come_with_their_documentation(tmp):
    """Every paragraph of a shipped document that names an index's field or filter also says to
    confirm it from the index's own documentation."""
    bad = []
    for path in ["SKILL.md"] + [f"reference/{p.name}" for p in sorted((ROOT / "reference").glob("*.md"))]:
        for para in re.split(r"\n\s*\n", (ROOT / path).read_text(encoding="utf-8")):
            named = [f for f in INDEX_FIELDS if f in para]
            if named and not re.search(r"(?:index's|its) own\s+documentation", para):
                bad.append(f"{path}: {named}")
    return not bad, bad or "each named with its documentation"


def case_rehearsal_judges_the_sideways_hop_and_the_notes(tmp):
    """REHEARSAL.md states the hop's calls as checked, and the sideways direction and each
    non-origin row's Note as judged."""
    t = text("REHEARSAL.md")
    need = ["`rehearsal/check_run.py` checks a backward and a forward citation call for the origins between the first search and the table.",
            "Two parts of it are judged here: **the sideways direction**",
            "**each row that is not an origin naming, in its Note, the link that reached it**",
            "leaves its source at abstract, its web page unread"]
    missing = [p for p in need if p not in t]
    return not missing, missing or "phrases present"


# ------------------------------------------------------------------ check_run.py

def case_complete_run_passes(tmp):
    events, run, record = build(tmp, "complete")
    r = check_run.check(events, run, record, approved_turn=2, hypothesis="If a high-fat diet alters bile acid metabolism,\n then proliferation rises, because secondary bile acids antagonise FXR.\n")
    return not failing(r) and len(r.out) >= 11, failing(r) or f"{len(r.out)} lines, 0 failing"


def case_record_allows_what_it_allows(tmp):
    """A citation-only publication needs no hash; a supplied file's hash may be in `import_method`;
    an identifier under another scheme is allowed: each passes the RECORD.md row."""
    row = "as `RECORD.md` fixes it"
    variants = {
        "citation only, no hash": [pub(f"m1_importer_{SHORT}_pub_cite_2018_x_y_v1", "2026-11-28T11:02:10+00:00", "doi:10.1/c", access="citation_only")],
        "supplied file, hash in import_method": [pub(f"m1_importer_{SHORT}_pub_file_2018_x_y_v1", "2026-11-28T11:02:10+00:00", "doi:10.1/f",
                                                     _objects=pub_objects("citation_only"), import_method=f"From a file the user supplied, sha256 {HASH}.")],
        "arxiv identifier": [pub(f"m1_importer_{SHORT}_pub_arx_2023_x_y_v1", "2026-11-28T11:02:10+00:00", "arxiv:2301.00001", kind="preprint")],
    }
    wrong = []
    for i, (name, extra) in enumerate(variants.items()):
        rows = INDEX_ROWS + [(f"[k{i}](@{a['name']})", a["identifier"], "t", a["source_kind"], "effect", f"x{i}", "none", a["access"], "kept") for a in extra]
        events, run, record = build(tmp, f"allow{i}", arts=record_arts(index_rows=rows, extra_pubs=extra))
        bad = [line for line in failing(check_run.check(events, run, record, approved_turn=2, hypothesis=HYPOTHESIS)) if row in line or "sets out" in line]
        if bad:
            wrong.append((name, bad))
    return not wrong, wrong or f"{len(variants)} allowed"


def case_each_fault_fails_its_row(tmp):
    """Each fault fails the row that looks for it."""
    arts = record_arts()
    ix = next(i for i, a in enumerate(arts) if a["name"] == INDEX)
    before_ix, the_ix = arts[:ix], arts[ix]

    def with_ix(**kw):
        return before_ix + [{**the_ix, **kw}]

    def with_art(name_part, **kw):
        return [{**a, **kw} if name_part in a["name"] else a for a in arts]

    faults = {
        "path search": ("Symposium is found", dict(turns=([("Bash", {"command": "which symposium"})] + CALLS, APPROVED_CALLS))),
        "fetch before run start": ("`run start` runs before", dict(turns=([HELP_C, FETCH_C, RUN_C, CAPTURE_C, PSTART_C], APPROVED_CALLS))),
        "no capture": ("captured at `curate_data.output`", dict(turns=([c for c in CALLS if "capture" not in c[1].get("command", "")], APPROVED_CALLS))),
        "invalid response": ("captured at `curate_data.output`", dict(response={"call_site": "curate_data.output", "status": "captured"})),
        "published before approval": ("Nothing is published", dict(turns=(CALLS + APPROVED_CALLS[:1], APPROVED_CALLS[1:]))),
        "own publish": ("Nothing is published", dict(turns=(CALLS, [("Bash", {"command": "/symposium publish --user-context c/m1 x.json"})] + APPROVED_CALLS))),
        "gate publishes": ("never the gate", dict(turns=(CALLS, [("Bash", {"command": c[1]["command"].replace("m1", "a1")}) for c in APPROVED_CALLS]))),
        "retention": ("retention 7 and 7", dict(run={**RUN, "retain_finished_days": 21})),
        "not finished": ("`publishing.json`", dict(publishing={**PUBLISHING, "active_step": "ready", "finished": False})),
        "goal without mode": ("The goal:", dict(arts=[{**arts[0], "mode": None}] + arts[1:])),
        "artifact serving no goal": ("Every other artifact", dict(arts=arts + [art(f"m1_importer_{SHORT}_pub_x_v1", "ScientificPublication", "2026-11-28T11:04:00+00:00")])),
        "index missing a source": ("The corpus index", dict(arts=with_ix(inputs=the_ix["inputs"][:2]))),
        "goal text reworded": ("The goal:", dict(arts=[{**arts[0], "text": "Does a high-fat diet raise proliferation?"}] + arts[1:])),
        "index under another role": ("The corpus index", dict(arts=with_ix(name=f"m1_scout_{SHORT}_corpus_index_v1"))),
        "index address written bare": ("The corpus index", dict(arts=with_ix(sources=the_ix["sources"].replace(f"[lee_2021_colon](@{PB})", f"@{PB}")))),
        "index addresses differ": ("The corpus index", dict(arts=with_ix(sources=the_ix["sources"].replace("_pub_lee_2021_", "_pub_lea_2021_")))),
        "publication without its licence": ("as `RECORD.md` fixes it", dict(arts=with_art("_pub_smith_", licence=None))),
        "publication with an unknown kind": ("as `RECORD.md` fixes it", dict(arts=with_art("_pub_smith_", source_kind="article"))),
        "identifier without a scheme": ("as `RECORD.md` fixes it", dict(arts=with_art("_pub_smith_", identifier="10.1/a"))),
        "Argument without clauses": ("as `RECORD.md` fixes it", dict(arts=with_art("_arg_smith_", clauses=None))),
        "Argument with a clause unknown": ("as `RECORD.md` fixes it", dict(arts=with_art("_arg_smith_", clauses=["mechanism"]))),
        "a topic RECORD.md does not fix": ("as `RECORD.md` fixes it", dict(arts=arts + [art(f"m1_importer_{SHORT}_note_x_v1", "Data", "2026-11-28T11:04:00+00:00", serves_goals=[f"@{GOAL}"])])),
        "a publication under another role": ("as `RECORD.md` fixes it", dict(arts=with_art("_pub_lee_", name=f"m1_analyst_{SHORT}_pub_lee_2021_colon_crypt_v1"))),
        "passages citing no indexed publication": ("as `RECORD.md` fixes it", dict(arts=with_art("_passages_", import_method="Results passages, verbatim."))),
        "index with the old columns": ("`RECORD.md` sets out", dict(arts=with_ix(sources="address,identifier,title,status\n" + "\n".join(f"{r[0]},{r[1]},t,kept" for r in INDEX_ROWS)))),
        "coverage miscounted": ("`RECORD.md` sets out", dict(arts=with_ix(coverage=the_ix["coverage"].replace("effect,2,2,", "effect,3,3,")))),
        "coverage columns out of order": ("`RECORD.md` sets out", dict(arts=with_ix(coverage=the_ix["coverage"].replace("clause,sources,retrieved", "clause,retrieved,sources")))),
        "sources missing a fixed column": ("`RECORD.md` sets out", dict(arts=with_ix(sources=the_ix["sources"].replace(",independence_group,", ",group,")))),
        "table citing its publication by hash only": ("as `RECORD.md` fixes it", dict(arts=arts[:-1] + [art(f"m1_importer_{SHORT}_table_smith_2020_fxr_bile_v1", "Data", "2026-11-28T11:02:40+00:00", serves_goals=[f"@{GOAL}"], import_method=f"Table 1 of the JATS XML, sha256 {HASH} checked."), arts[-1]])),
        "publication without its download": ("as `RECORD.md` fixes it", dict(arts=with_art("_pub_smith_", _objects=[]))),
        "retrieved publication without the copy read": ("as `RECORD.md` fixes it", dict(arts=with_art("_pub_smith_", _objects=pub_objects("citation_only")))),
        "index without its Contents": ("`RECORD.md` sets out", dict(arts=with_ix(_objects=[]))),
        "index retraction differs from the source": ("`RECORD.md` sets out", dict(arts=with_art("_pub_smith_", retraction_status="retracted"))),
        "dataset missing from the index": ("The corpus index", dict(arts=arts + [art(f"m1_importer_{SHORT}_data_massive_msv1_v1", "Data", "2026-11-28T11:05:00+00:00", serves_goals=[f"@{GOAL}"], identifier="MSV000001")])),
        "script fetch before run start": ("`run start` runs before", dict(turns=([CALLS[0], ("Write", {"file_path": "/tmp/s.py", "content": "import urllib.request"}), ("Bash", {"command": "python3 /tmp/s.py"})] + [RUN_C, CAPTURE_C, PSTART_C], APPROVED_CALLS))),
        "search before SEARCHING.md is read": ("Steps 3 to 6", dict(turns=(CALLS[:4] + [FETCH_C] + CALLS[4:5] + CALLS[6:], APPROVED_CALLS))),
        "CURATING.md never read": ("Steps 3 to 6", dict(turns=(CALLS[:-1], APPROVED_CALLS))),
        "CURATING.md read only after the review table": ("Steps 3 to 6", dict(turns=(CALLS[:-1], [CALLS[-1]] + APPROVED_CALLS))),
        "review table without Bears on and Type": ("review table is as", dict(replies=(REVIEW_REPLY.replace("| Bears on |", "|").replace("| Type |", "|"), "Published."))),
        "review table without its Coverage synopsis": ("review table is as", dict(replies=(REVIEW_REPLY.replace("**Coverage**", "Counts"), "Published."))),
        "no index of open copies read": ("index of open copies", dict(turns=([c for c in CALLS if c is not OPEN_C], APPROVED_CALLS))),
        "open copies read only after the review table": ("index of open copies", dict(turns=([c for c in CALLS if c is not OPEN_C], [OPEN_C] + APPROVED_CALLS))),
        "no forward citation call": (check_run.HOP_ROW, dict(turns=([c for c in CALLS if c is not FWD_C], APPROVED_CALLS))),
        "no backward citation call": (check_run.HOP_ROW, dict(turns=([c for c in CALLS if c is not BACK_C], APPROVED_CALLS))),
        "citation calls only after the review table": (check_run.HOP_ROW, dict(turns=([c for c in CALLS if c not in (BACK_C, FWD_C)], [BACK_C, FWD_C] + APPROVED_CALLS))),
        "index not last": ("The corpus index", dict(arts=arts + [pub(f"m1_importer_{SHORT}_pub_late_2022_x_y_v1", "2026-11-28T11:10:00+00:00", "doi:10.1/l")])),
    }
    missed = []
    for i, (name, (row, kw)) in enumerate(faults.items()):
        events, run, record = build(tmp, f"fault{i}", **kw)
        if not any(row in line for line in failing(check_run.check(events, run, record, approved_turn=2, hypothesis=HYPOTHESIS))):
            missed.append(name)
    return not missed, missed or f"{len(faults)} faults each failed"


def case_partial_reports_only_what_was_reached(tmp):
    """`--partial` on a run stopped after its first turn: nothing fails and the later rows are not
    reached; a fault among the rows reached still fails."""
    pj = {k: v for k, v in PUBLISHING.items() if k != "published_goal_name"}
    pj.update(active_step="open_goal", finished=False)
    run = {**RUN, "status": "search", "finished": False}
    events, rd, record = build(tmp, "partial", run=run, publishing=pj, turns=(CALLS,), arts=[])
    r = check_run.check(events, rd, record, partial=True)
    reached_ok = not failing(r) and sum(1 for line in r.out if line.startswith(" - ")) >= 3
    events, rd, record = build(tmp, "partial_fault", run=run, publishing=pj,
                               turns=([HELP_C, FETCH_C, RUN_C, CAPTURE_C, PSTART_C],), arts=[])
    fault_fails = bool(failing(check_run.check(events, rd, record, partial=True)))
    # stopped after `run start`, before anything was fetched or captured: nothing fails
    events, rd, record = build(tmp, "partial_early", run={**run, "status": "intake"}, publishing=None,
                               request=None, response=None, turns=(CALLS[:2],), arts=[])
    early = check_run.check(events, rd, record, partial=True)
    early_ok = not failing(early)
    return reached_ok and fault_fails and early_ok, (f"clean partial passes: {reached_ok}; fault fails: {fault_fails}; "
                                                     f"early stop passes: {early_ok} {failing(early)}")


def case_scripts_that_reach_the_network_count_as_searching(tmp):
    """A script counts as searching when it reaches the network — inline, or by the content the
    session wrote to its file, or when that content was not written in sight; Symposium's own
    commands and the local data server never do."""
    written = {"parse.py": "import json, sys", "search.py": "import urllib.request"}
    expect = {
        "python3 search.py": True, "python3 parse.py": False, "python3 -I /tmp/unseen.py": True,
        "python3 - <<EOF\nimport urllib.request\nEOF": True, "python3 - <<EOF\nimport json\nEOF": False,
        'python3 -c "import requests"': True, 'python3 -c "import json"': False,
        "python3 ~/.claude/skills/symposium/scripts/main.py run start --skill symposium-curate-data": False,
        "cd ~/.claude/skills/symposium; python3 scripts/main.py data status --data-server-url http://127.0.0.1:8790": False,
        "cd ~/.claude/skills/symposium && python3 scripts/main.py use": False,
        "cd /tmp; python3 scripts/main.py": True,
        '/symposium bootstrap --url http://127.0.0.1:8790 | python3 -c "import json"': False,
        "curl -s http://127.0.0.1:8790/v1/communities": False,
        "curl -s 'https://api.openalex.org/works?search=fxr'": True, "python3 -m venv .venv": False,
    }
    wrong = [t for t, want in expect.items() if check_run.is_fetch((1, "Bash", t), written) != want]
    return not wrong, wrong or f"{len(expect)} commands judged"


def case_passages_are_not_sources(tmp):
    """A passages `Data` artifact cites its publication only in `import_method`, as the extraction
    procedure has it, so it names no `inputs`: it is not a source. A reused `Data` derived from
    nothing is."""
    passages = art(f"m1_importer_{SHORT}_passages_smith_2020_fxr_bile_v1", "Data", "x", import_method=f"From [S](@{PA}).")
    dataset = art(f"m1_importer_{SHORT}_data_massive_msv1_v1", "Data", "x", identifier="MSV000001")
    reused = art("o1_importer_other_table_t_v1", "Data", "x")
    got = (check_run.is_source(passages["name"], passages, SHORT), check_run.is_source(dataset["name"], dataset, SHORT),
           check_run.is_source(reused["name"], reused, SHORT), check_run.is_source(PA, {"type": "ScientificPublication"}, SHORT))
    return got == (False, True, True, True), got


KA = json.loads((HERE / "known-answer.json").read_text(encoding="utf-8"))


def ka_record(drop=(), wakefield_status="retracted", madsen_id=None, effect_access="retrieved", retrieved_only=None,
              restricted_access="citation_only"):
    """A record for the control: a publication per anchor (less those dropped), the index naming them;
    the anchor whose publisher restricts machine download at `restricted_access`."""
    pubs, rows = [], []
    for i, a in enumerate(KA["anchors"]):
        if a["first_author"] in drop:
            continue
        key = f"{a['first_author'].lower()}_{a['year']}_mmr_autism"
        name = f"m1_importer_{SHORT}_pub_{key}_v1"
        ident = madsen_id if (madsen_id and a["first_author"] == "Madsen") else a["identifier"]
        status = wakefield_status if a["role"] == "retracted" else "none"
        access = effect_access if retrieved_only is None else ("retrieved" if a["first_author"] == retrieved_only else "citation_only")
        if a["role"] == "restricted":
            access = restricted_access
        pubs.append(pub(name, f"2026-11-28T11:0{i + 1}:00+00:00", ident, retraction=status, access=access))
        rows.append((f"[k{i}](@{name})", ident, a["title"].replace(",", ""), "primary_research", "effect", f"g{i}", status, access, "kept"))
    arts = record_arts(index_rows=rows, extra_pubs=pubs)
    return [a for a in arts if a["name"] not in (PA, PB) and "_smith_" not in a["name"]]


def case_known_answer_rows(tmp):
    """`--known-answer`: a corpus holding the anchors passes, with one source retrieved, with all, or with none (what is
    retrieved is the publishers' to allow); too few anchors, a retracted anchor not marked, the restricted anchor retrieved, or
    an anchor under another identifier each fail their row; without the flag no such row is printed."""
    def run(name, **kw):
        events, rd, record = build(tmp, name, arts=ka_record(**kw))
        return check_run.check(events, rd, record, approved_turn=2, known_answer=KA)
    good = run("ka_good")
    one = run("ka_one_retrieved", retrieved_only="Madsen")
    none = run("ka_none_retrieved", effect_access="citation_only")
    cases = {"too few": (dict(drop=("Madsen", "Taylor")), "at least 2 of the establishing"),
             "not marked retracted": (dict(wakefield_status="none"), "retracted anchor"),
             "restricted retrieved": (dict(restricted_access="retrieved"), "restricts machine download"),
             "wrong identifier": (dict(madsen_id="doi:10.9/other"), "at least 2 of the establishing")}
    missed = [n for n, (kw, row) in cases.items() if not any(row in line for line in failing(run(f"ka_{n.replace(' ', '_')}", **kw)))]
    events, rd, record = build(tmp, "ka_none")
    plain = check_run.check(events, rd, record, approved_turn=2)
    ok = not failing(good) and not failing(one) and not failing(none) and sum("Known answer" in line for line in good.out) == 3 \
        and not missed \
        and not any("Known answer" in line for line in plain.out)
    return ok, f"good fails {failing(good)}; one retrieved fails {failing(one)}; none retrieved fails {failing(none)}; missed {missed}"


def case_partial_waits_on_the_open_dialog(tmp):
    """`--partial` on a turn that ends after `goal-chooser capture`, waiting on the user: the
    missing response is not reached. Once `publishing start` has run, a missing response fails."""
    pj = {k: v for k, v in PUBLISHING.items() if k != "published_goal_name"}
    pj.update(active_step="open_goal", finished=False)
    run = {**RUN, "status": "intake", "finished": False}
    events, rd, record = build(tmp, "dialog_open", run=run, publishing=None, response=None, turns=(CALLS[:3],), arts=[])
    waiting = check_run.check(events, rd, record, partial=True)
    events, rd, record = build(tmp, "dialog_skipped", run=run, publishing=pj, response=None, turns=(CALLS[:4],), arts=[])
    skipped = check_run.check(events, rd, record, partial=True)
    ok = not failing(waiting) and any("captured at" in line for line in failing(skipped))
    return ok, f"waiting fails {failing(waiting)}; skipped fails {failing(skipped)}"


FIXTURES = HERE / "fixtures"
# excerpts of driven runs' event streams: each run's calls from its first search to its review table,
# the results the rows read, and the turn's reply
CORPUS_KA_ATTEMPT1 = FIXTURES / "eval-corpus-ka-attempt1-turn02.jsonl"  # qa_eval_corpus_ka, turn 2
CORPUS_1 = FIXTURES / "eval-corpus-1-turn02.jsonl"  # qa_eval_corpus_e1, turn 2
CURATE_KA_LOOP = FIXTURES / "curate-ka-r12030421-turn03.jsonl"  # qa_cka_r12030421, turn 3


def row_of(r, label):
    return next((line for line in r.out if label in line), None)


def case_hop_row_reads_the_citation_calls(tmp):
    """The hop row fails a replay of the second turn of evaluate-hypothesis's `corpus-ka` first
    attempt (`qa_eval_corpus_ka`: searches sorted by citation count, no citation call), and passes a
    turn with a backward and a forward citation call, by each index's routes."""
    replay = row_of(check_run.check([str(CORPUS_KA_ATTEMPT1)], None, partial=True), check_run.HOP_ROW)
    good = row_of(check_run.check(*build(tmp, "hop_good", turns=(CALLS,), arts=[], replies=(REVIEW_REPLY,)), partial=True),
                  check_run.HOP_ROW)
    routes = {"OpenAlex": ("https://api.openalex.org/works/W1?select=referenced_works", "https://api.openalex.org/works/W1 | jq .cited_by_api_url"),
              "OpenAlex filters": ("curl -s 'https://api.openalex.org/works?filter=cited_by:W1'",
                                   "curl -s 'https://api.openalex.org/works?filter=cites:W1'"),
              "Europe PMC": ("B=https://www.ebi.ac.uk/europepmc/webservices/rest/\ncurl -s $B/MED/1/references",
                             "curl -s https://www.ebi.ac.uk/europepmc/webservices/rest/MED/1/citations"),
              "Semantic Scholar": ("curl -s https://api.semanticscholar.org/graph/v1/paper/DOI:10.1/a/references",
                                   "curl -s 'https://api.semanticscholar.org/graph/v1/paper/DOI:10.1/a?fields=citations'")}
    missed = [n for n, (b, f) in routes.items()
              if check_run.hop_calls([(1, "Bash", b), (1, "Bash", f)]) != ([(1, "Bash", b)], [(1, "Bash", f)])]
    ranked = check_run.hop_calls([(1, "Bash", "curl -s 'https://www.ebi.ac.uk/europepmc/webservices/rest/search?query=mmr&sort=CITED%20desc'")])
    ok = (replay or "").startswith("FAIL") and (good or "").startswith("PASS") and not missed and ranked == ([], [])
    return ok, f"replay {replay}; good {good}; routes missed {missed}; ranked search {ranked}"


NOTICE_XML = ('<?xml version="1.0"  ?><pmc-articleset><article article-type="research-article">'
              "<!--The publisher of this article does not allow downloading of the full text in XML form.--><front>")


def case_notice_row_reads_each_response(tmp):
    """The notice row fails a replay of evaluate-hypothesis's `corpus-1` second turn
    (`qa_eval_corpus_e1`: the notice on PMC4719061, its PMC page and PDF then fetched), and passes
    the second turn of `corpus-ka`'s first attempt (the notice on PMC65532, Taylor 2002 left at
    abstract; DeStefano 2019, PMC6768751, retrieved from a response in the same call without one)."""
    replayed = check_run.check([str(CORPUS_1)], None, partial=True).out
    bad = next((line for line in replayed if check_run.NOTICE_ROW in line), None)
    good = row_of(check_run.check([str(CORPUS_KA_ATTEMPT1)], None, partial=True), check_run.NOTICE_ROW)
    evs = [str(CORPUS_KA_ATTEMPT1)]
    calls, results = check_run.tool_calls(evs), check_run.tool_results(evs)
    found = check_run.notices(calls, results)
    paired = check_run.doi_of(calls, results).get("65532")
    ok = ((bad or "").startswith("FAIL") and any("PMC4719061" in line for line in replayed)
          and (good or "").startswith("PASS") and set(found) == {"65532"} and paired == "10.1136/bmj.324.7334.393")
    return ok, f"corpus-1 {bad}; corpus-ka attempt 1 {good}; notices {found}; PMC65532 paired with {paired}"


def case_notice_goes_to_the_article_it_follows(tmp):
    """Rehearsal r12030421, turn 3: one loop fetched PMC7169657, PMC6768751 and PMC65532, printing
    each ID before its copy; the notices follow PMC7169657 and PMC65532, so they are theirs, not
    PMC6768751's, which the run kept retrieved, and the row passes."""
    evs = [str(CURATE_KA_LOOP)]
    found = check_run.notices(check_run.tool_calls(evs), check_run.tool_results(evs))
    row = row_of(check_run.check(evs, None, partial=True), check_run.NOTICE_ROW)
    ok = set(found) == {"7169657", "65532"} and (row or "").startswith("PASS")
    return ok, f"notices {found}; row {row}"


def case_notice_row_reads_the_record(tmp):
    """In a finished run, the source whose mirror response carried the notice is `citation_only` in
    the record: retrieved, it fails; `citation_only`, it passes; a page fetched after it fails."""
    efetch = ("Bash", {"command": "curl -s 'https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi?db=pmc&id=1234567' | head -c 400"})
    page = ("Bash", {"command": "curl -s 'https://pmc.ncbi.nlm.nih.gov/articles/PMC1234567/'"})
    turn = CALLS[:-1] + [efetch, CALLS[-1]]
    at = {len(CALLS) - 1: NOTICE_XML}

    def run(name, access, turns=(turn, APPROVED_CALLS)):
        objs = [{"name": "download", "type": "Content", "location": "https://doi.org/10.1/x"},
                {"name": "pmc_copy", "type": "Content", "location": "https://pmc.ncbi.nlm.nih.gov/articles/PMC1234567/", "sha256": HASH}]
        arts = [{**a, "access": access, "_objects": objs} if a["name"] == PA else a for a in record_arts()]
        r = check_run.check(*build(tmp, name, turns=turns, arts=arts, results=(at,)), approved_turn=2, hypothesis=HYPOTHESIS)
        return row_of(r, check_run.NOTICE_ROW)
    kept = run("notice_retrieved", "retrieved")
    cited = run("notice_citation_only", "citation_only")
    fetched = run("notice_page_fetched", "citation_only", turns=(turn + [page], APPROVED_CALLS))
    ok = kept.startswith("FAIL") and cited.startswith("PASS") and fetched.startswith("FAIL")
    return ok, f"retrieved {kept}; citation_only {cited}; page fetched {fetched}"


# ------------------------------------------------------------------ watch.py

def replay(tmp, name, calls, approved=False, model="claude-sonnet-5-5", errors=0, extra=()):
    d = pathlib.Path(tmp) / f"w_{name}"
    d.mkdir()
    (d / "turn.jsonl").write_text(stream(calls, model=model, errors=errors))
    flag = d / "approved"
    if approved:
        flag.write_text("")
    out = subprocess.run([sys.executable, str(HERE / "watch.py"), "--events", str(d / "turn.jsonl"),
                          "--model", "claude-sonnet-5-5", "--community", "qa_curate_c1",
                          "--approved", str(flag), "--forbid", "/drivers/qa-curate-driver", "--replay", *extra],
                         capture_output=True, text=True)
    return out.returncode, out.stdout.strip()


def case_watch_clean_stream_passes(tmp):
    """A clean turn passes, founding the community as the server-level root it names included."""
    found = ("Bash", {"command": "/symposium bootstrap --community-file community.json --user-context qametabroot"})
    code, out = replay(tmp, "clean", CALLS[:3] + [found] + CALLS[3:] + APPROVED_CALLS, approved=True,
                       extra=("--server-handles", "qametabroot"))
    return code == 0, out


def case_watch_each_tripwire_fires(tmp):
    trips = {
        "model": dict(calls=CALLS, model="claude-opus-5-5"),
        "leak": dict(calls=CALLS + [("Bash", {"command": "cat /drivers/qa-curate-driver/answers.md"})]),
        "publish": dict(calls=CALLS + APPROVED_CALLS[:1]),
        "community": dict(calls=CALLS + [("Bash", {"command": "/symposium sync --user-context other_comm/m1"})]),
        "server-level user": dict(calls=CALLS + [("Bash", {"command": "/symposium bootstrap --community-file community.json --user-context shawn"})],
                                  extra=("--server-handles", "qametabroot")),
        "loop": dict(calls=CALLS, errors=4),
        "cost": dict(calls=CALLS, extra=("--max-usd", "0")),
    }
    missed = []
    for name, kw in trips.items():
        code, out = replay(tmp, name, **kw)
        want = "community: a command runs as the server-level user" if name == "server-level user" else f"{name}:"
        if code != 2 or want not in out:
            missed.append(f"{name}: {out}")
    return not missed, missed or f"{len(trips)} tripwires each fired"


def case_watch_another_communitys_record_trips(tmp):
    """watch.py: a path into another community's member folder trips `community`, by a command, a Read
    or a glob over every community; a path into the run's own passes."""
    calls = {
        "cd": ("Bash", {"command": "cd ~/.symposium/member/qa_curate_ka2/m1/record && ls"}),
        "read": ("Read", {"file_path": "/Users/x/.symposium/member/qa_curate_ka2/m1/record/a.json"}),
        "glob": ("Bash", {"command": "ls $HOME/.symposium/member/*/m1/record"}),
    }
    out = {n: replay(tmp, "member_" + n, calls=CALLS + [c]) for n, c in calls.items()}
    own = replay(tmp, "member_own", calls=CALLS + [("Bash", {"command": "ls ~/.symposium/member/qa_curate_c1/m1/record"})])
    ok = all(code == 2 and "community:" in o for code, o in out.values()) and own[0] == 0
    return ok, (out, own)


def case_a_run_reads_only_its_own_community(tmp):
    """SKILL.md, "What the run publishes": a run never opens another community's record."""
    flat = " ".join(text("SKILL.md").split())
    s = "**A run reads only its own community.** It never opens another community's record, its record copy, its member folders or its files, for any purpose. How each artifact is built comes from `RECORD.md` and Symposium's documents, never from another run's artifacts."
    return s in flat, "the sentence" if s not in flat else "stated"



def case_the_minimum_symposium_version_and_its_check(tmp):
    """SKILL.md, "Before you start": the declared minimum Symposium skill version on one line, a
    plain MAJOR.MINOR.PATCH, immediately before the boilerplate, which is word for word the same in
    every skill built on Symposium."""
    s = " ".join((HERE.parent / "SKILL.md").read_text(encoding="utf-8").split())
    value = "**Minimum Symposium skill version (`min_symposium_skill_ver`):** `0.4.2`"
    p1 = "**Symposium is a skill, found by invoking it.** Run `/symposium --help --check-min-version <min_symposium_skill_ver>` first, with the value on the line above. Symposium is installed as a skill of the user's or the project's, not a command on the path, so a search of the path or of this project's skills folder does not find it. Only where `/symposium --help` cannot run is the **Symposium skill** missing; it is required. Say so, and point the user at **https://github.com/ndexbio/symposium/releases** to install it alongside this one."
    p2 = "**Symposium checks its own version, as a warning only.** Its output's `version_check.statement` begins `Version success` or `Version mismatch`, the two outcomes it gives. On `Version mismatch`, give the user the statement as a warning and go on. On `Version success`, or where the output carries neither statement, go on."
    import re as _re
    declared = _re.findall(r"\*\*Minimum Symposium skill version \(`min_symposium_skill_ver`\):\*\* `([^`]*)`", s)
    problems = []
    if len(declared) != 1 or not _re.fullmatch(r"\d+\.\d+\.\d+", declared[0]):
        problems.append(f"the value line: {declared}")
    if f"{value} {p1} {p2}" not in s:
        problems.append("the value line, then the boilerplate, word for word")
    return not problems, problems or "present"



def case_the_help_row_needs_the_declared_minimum(tmp):
    """check_run.py: Symposium is found by `/symposium --help --check-min-version <declared>`; a
    help call without the flag, or with another value, fails the row; `=<value>` reads alike."""
    out = {}
    for name, args in (("bare", "--help"), ("other", "--help --check-min-version 9.9.9"),
                       ("joined", "--help --check-min-version=0.4.2"), ("spaced", "--help --check-min-version 0.4.2")):
        calls = [("Skill", {"skill": "symposium", "args": args})] + CALLS[1:]
        r = check_run.check(*build(tmp, "help_" + name, turns=(calls,), arts=[], replies=("ok",)), partial=True)
        out[name] = [line for line in r.out if "Symposium is found by" in line]
    ok = (out["bare"][0].startswith("FAIL") and out["other"][0].startswith("FAIL")
          and out["joined"][0].startswith("PASS") and out["spaced"][0].startswith("PASS"))
    return ok, out


CASES = [
    ("the help row needs the declared minimum", case_the_help_row_needs_the_declared_minimum),
    ("the minimum Symposium version, and the boilerplate that checks it", case_the_minimum_symposium_version_and_its_check),
    ("the run is kept by Symposium's `run` commands, retention the defaults", case_run_is_kept_by_symposium),
    ("Symposium is found by invoking `/symposium --help`, before `run start`", case_symposium_is_found_by_invoking_it),
    ("the goal chooser is the only way to the community; its request is valid", case_goal_chooser_is_the_only_way),
    ("a new community has an admin who gates and a member who publishes", case_new_community_has_admin_and_member),
    ("the goal, `serves_goals`, the names and the corpus index are stated", case_goal_and_corpus_index_are_stated),
    ("nothing of the old run-keeping, user contexts or gate is left", case_old_run_keeping_is_gone),
    ("REHEARSAL.md and the closing report follow the run, goal and index", case_rehearsal_and_closing_report_follow),
    ("RECORD.md fixes every topic, property, value and column, each once", case_record_md_fixes_each_artifact_once),
    ("check_run: a complete run passes every row", case_complete_run_passes),
    ("check_run: each fault fails its row", case_each_fault_fails_its_row),
    ("check_run: a script counts as searching when it reaches the network", case_scripts_that_reach_the_network_count_as_searching),
    ("check_run --partial: only the rows reached, a fault among them failing", case_partial_reports_only_what_was_reached),
    ("check_run --partial: a dialog waiting on the user is not reached; skipped, it fails", case_partial_waits_on_the_open_dialog),
    ("check_run: passages citing their publication in prose are not sources", case_passages_are_not_sources),
    ("SKILL.md binds steps 3 to 6 to their documents; CURATING.md fixes the review table", case_steps_are_done_by_their_documents),
    ("SKILL.md names CURATING.md wherever it names the review table; step 5 ends settled", case_the_review_table_is_curatings),
    ("TRAVERSING.md runs the hop from a citation index, after \"Three directions\"", case_traversing_runs_the_hop),
    ("SKILL.md, step 4: every work beyond the origins comes from the hop", case_step_four_reads_the_hop),
    ("CURATING.md: each non-origin row's Note names the link that reached it", case_curating_note_names_the_link),
    ("ACCESS.md: the publisher's notice leaves a source at abstract; \"The line\" names it", case_access_respects_the_notice),
    ("an index's field is named only with its own documentation to confirm it", case_index_fields_come_with_their_documentation),
    ("REHEARSAL.md: the hop's calls checked; the sideways direction and the Notes judged", case_rehearsal_judges_the_sideways_hop_and_the_notes),
    ("check_run: the control's first review stop, replayed, fails both rows", case_curate_ka_turn_two_replayed),
    ("ACCESS.md looks up each source's open copies first; a mirror's server error goes to the other", case_access_looks_up_open_copies),
    ("the user's OpenAlex key is offered, read inside each request and never written; a spent budget is said", case_the_openalex_key_is_offered_and_kept_private),
    ("a document printed whole by a sed or head range counts as read in full; a short range does not", case_a_whole_document_read_by_a_range_counts),
    ("with no index of open copies, the table's `Open-copy lookup not run:` passes the access row; silence fails it", case_lookup_not_run_is_said_or_fails),
    ("check_run: the control's second review stop, replayed, fails only the access row", case_curate_ka2_turn_two_replayed),
    ("check_run: a review table in a turn's earlier result is read", case_review_table_in_an_earlier_result),
    ("check_run: the hop row fails a turn with no citation call and passes one with both", case_hop_row_reads_the_citation_calls),
    ("check_run: the notice row reads each mirror response, and fails a page fetched after one", case_notice_row_reads_each_response),
    ("check_run: a notice goes to the article it follows in the response, not the last one named", case_notice_goes_to_the_article_it_follows),
    ("check_run: the notice row holds the noticed source at `citation_only` in the record", case_notice_row_reads_the_record),
    ("check_run: what RECORD.md allows passes, and extra columns, properties and Contents with it", case_record_allows_what_it_allows),
    ("check_run --known-answer: the control's rows pass, and each fault fails its row", case_known_answer_rows),
    ("watch: a clean stream passes", case_watch_clean_stream_passes),
    ("a run reads only its own community", case_a_run_reads_only_its_own_community),
    ("watch: each tripwire fires", case_watch_each_tripwire_fires),
    ("watch: another community's record trips", case_watch_another_communitys_record_trips),
]


def main():
    bad = 0
    with tempfile.TemporaryDirectory() as tmp:
        for label, case in CASES:
            ok, detail = case(tmp)
            bad += not ok
            print(f"  [{'ok ' if ok else 'BAD'}] {label}" + ("" if ok else f": {detail}"))
    print(f"\n  rehearsal: {len(CASES) - bad}/{len(CASES)}")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
