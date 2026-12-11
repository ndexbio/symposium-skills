"""Offline checks of what curate-data ships: the statements SKILL.md, RECORD.md, TRAVERSING.md,
ACCESS.md, CURATING.md, SEARCHING.md and CLOSING-REPORT.md make about the run, the goal chooser and
its request, the goal, the corpus index, the hop, access and the review table, and the minimum
Symposium version with its boilerplate. Each case reads the skill's own files only.

    python3 tests/test_skill.py

Standard library only; exits 0 when every case passes.
"""

import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
SKILL = "symposium-curate-data"
CALL_SITE = "curate_data.output"
# SKILL.md, "Where the corpus is published": the call site's request, field by field
REQUEST = {"call_site": CALL_SITE, "skill": SKILL, "access": "publish", "communities": "exactly_one",
           "new_community": True, "goals_per_community": "none"}
# steps 3 to 6 and their documents (SKILL.md)
STEP_DOCS = ["SEARCHING.md", "TRAVERSING.md", "ACCESS.md", "CURATING.md"]
# the review table's header row (reference/CURATING.md, "The table")
REVIEW_HEADER = "| # | Source | Bears on | Stance | Type | Status | Note |"
# reference/RECORD.md: the corpus index's columns, the clauses and the values
INDEX_COLUMNS = ["address", "identifier", "title", "source_kind", "clauses", "independence_group",
                 "retraction_status", "access", "status", "reached_by"]
COVERAGE_COLUMNS = ["clause", "sources", "retrieved"]
CLAUSES = ["cause", "effect", "rationale"]
VALUES = {"source_kind": ["primary_research", "review", "preprint", "dataset"],
          "retraction_status": ["none", "retracted", "corrected", "expression_of_concern"],
          "access": ["retrieved", "citation_only"]}
# an index's fields and filters, as the shipped documents may name them
INDEX_FIELDS = ["`referenced_works`", "`cites:`", "`cited_by_api_url`", "`references`", "`citations`",
                "`open_access`", "`is_oa`", "`oa_locations`", "`best_oa_location`", "`oa_status`", "`locations`"]


def text(path):
    return " ".join((ROOT / path).read_text(encoding="utf-8").split())


def missing_in(path, need):
    s = text(path)
    return [p for p in need if p not in s]


def section(path, heading):
    """The text of the `## <heading>` section of a document, whitespace folded."""
    raw = (ROOT / path).read_text(encoding="utf-8")
    m = re.search(r"^## " + re.escape(heading) + r"\n(.*?)(?=^## |\Z)", raw, re.S | re.M)
    return " ".join(m.group(1).split()) if m else ""


def case_run_is_kept_by_symposium():
    """SKILL.md, "The run, and its working file": `run start` with this skill, the short-name rule
    and its correction, default retention, `publishing.json` written by Symposium, and a finished
    run's `status` set to `closed` before `run finish`."""
    m = missing_in("SKILL.md", [
        "`/symposium run start --skill symposium-curate-data --short-name <short_name>`",
        "The short name is lowercase letters and digits joined by underscores; where `run start` refuses one, correct it and run it again.",
        "Runs are kept for Symposium's default retention.",
        "**`publishing.json`** is written by Symposium's `publishing` commands",
        "Its `status` is one of `intake`, `search`, `review`, `publishing`, `closed`.",
        "Once it is given, set `status` to `closed` in `run.json`, then run `/symposium run finish`"])
    return not m, m or "phrases present"


def case_symposium_is_found_by_invoking_it():
    """SKILL.md, "Before you start": `/symposium --help` first; no path search; `run start` before
    anything is searched."""
    m = missing_in("SKILL.md", [
        "**Symposium is a skill, found by invoking it.** Run `/symposium --help --check-min-version <min_symposium_skill_ver>` first",
        "a search of the path or of this project's skills folder does not find it",
        "before you search or write anything."])
    return not m, m or "phrases present"


def case_the_minimum_symposium_version_and_its_check():
    """SKILL.md, "Before you start": the declared minimum Symposium skill version on one line, a
    plain MAJOR.MINOR.PATCH, immediately before the boilerplate, which is word for word the same in
    every skill built on Symposium."""
    s = text("SKILL.md")
    value = "**Minimum Symposium skill version (`min_symposium_skill_ver`):** `0.4.3`"
    p1 = "**Symposium is a skill, found by invoking it.** Run `/symposium --help --check-min-version <min_symposium_skill_ver>` first, with the value on the line above. Symposium is installed as a skill of the user's or the project's, not a command on the path, so a search of the path or of this project's skills folder does not find it. Only where `/symposium --help` cannot run is the **Symposium skill** missing; it is required. Say so, and point the user at **https://github.com/ndexbio/symposium/releases** to install it alongside this one."
    p2 = "**Symposium checks its own version, as a warning only.** Its output's `version_check.statement` begins `Version success` or `Version mismatch`, the two outcomes it gives. On `Version mismatch`, give the user the statement as a warning and go on. On `Version success`, or where the output carries neither statement, go on."
    declared = re.findall(r"\*\*Minimum Symposium skill version \(`min_symposium_skill_ver`\):\*\* `([^`]*)`", s)
    problems = []
    if len(declared) != 1 or not re.fullmatch(r"\d+\.\d+\.\d+", declared[0]):
        problems.append(f"the value line: {declared}")
    if f"{value} {p1} {p2}" not in s:
        problems.append("the value line, then the boilerplate, word for word")
    return not problems, problems or "present"


def case_goal_chooser_is_the_only_way():
    """SKILL.md, "Where the corpus is published": the goal chooser alone finds the community,
    capture runs also where the prompt names it, and the one request it states carries the fields
    the prose sets out."""
    m = missing_in("SKILL.md", [
        "**The goal chooser is the only way the run finds its community and what it reuses.**",
        "It runs `goal-chooser capture` also where the user's prompt already names the community; only the dialog that follows capture writes a response.",
        "`/symposium goal-chooser capture --skill symposium-curate-data --call-site curate_data.output`"])
    raw = (ROOT / "SKILL.md").read_text(encoding="utf-8")
    reqs = [json.loads(b) for b in re.findall(r"```json\n(.*?)```", raw, re.S)]
    site = [q for q in reqs if q.get("call_site") == CALL_SITE]
    if len(site) != 1:
        m.append(f"one request for {CALL_SITE}: {len(site)}")
    else:
        q = site[0]
        if not str(q.get("purpose") or "").strip():
            m.append("no purpose")
        m += [f"{k} {q.get(k)!r}" for k, v in REQUEST.items() if q.get(k) != v]
    return not m, m or "phrases present, the request as stated"


def case_new_community_has_admin_and_member():
    """SKILL.md: a new community is founded with an admin who gates and a member who publishes;
    `publishing start` runs before searching."""
    m = missing_in("SKILL.md", [
        "**A community to be created** is founded with two handles: its admin, who runs the gate and publishes nothing, and one member, who publishes every artifact.",
        "**Then start publishing, before searching**",
        "--goal-name-property short_name (--gate-handle <h> | --no-gate)`"])
    return not m, m or "phrases present"


def case_goal_and_corpus_index_are_stated():
    """SKILL.md, "What the run publishes, and under which names", and step 7: the goal and its
    properties, `serves_goals`, the names, the corpus index, and the publishing order."""
    m = missing_in("SKILL.md", [
        "Each run opens one `ResearchGoal`, publishing role `principal`, topic `goal`, its `text` the hypothesis word for word and nothing else",
        "| `skill` | `symposium-curate-data` |", "| `mode` | `curate_data` |",
        "**Every other artifact names that goal alone in `serves_goals`**",
        "**Every artifact is named `<account>_<role>_<short name>_<topic>_v<N>`**",
        "`corpus_index`, whose `inputs` name every source of the corpus by address",
        "with the tables `sources` and `coverage` that `RECORD.md` sets out",
        "**[reference/RECORD.md](reference/RECORD.md) fixes every artifact the run publishes**",
        "Every file the run writes goes there",
        "First activate the step `open_goal`",
        "the corpus index last; once it is accepted, run `/symposium publishing finish --skill symposium-curate-data --publisher-handle <member>`"])
    return not m, m or "phrases present"


def case_old_run_keeping_is_gone():
    """Nothing of the skill's own run-keeping, user contexts or gate starting is in its documents."""
    found = []
    for path in ["SKILL.md", "README.md"] + [str(p.relative_to(ROOT)) for p in (ROOT / "reference").glob("*.md")]:
        s = text(path)
        for phrase in ["Which run this agent session is working", "Who a command runs as", "--user-context",
                       "current/<pid>.json", "start Symposium's watching gate", "<community>-<short name>",
                       "establish where you are publishing", "Searching and curating still work"]:
            if phrase in s:
                found.append(f"{path}: {phrase}")
    return not found, found or "none"


def case_closing_report_names_the_goal_and_the_index():
    """CLOSING-REPORT.md: the goal served and the corpus index with its sources."""
    m = missing_in("reference/CLOSING-REPORT.md", ["serving the goal <@goal name>.",
                                                   "The corpus index <@corpus index name> names <n> sources"])
    return not m, m or "phrases present"


def case_steps_are_done_by_their_documents():
    """SKILL.md: steps 3 to 6 are each done by their document, read in full; CURATING.md fixes the
    review table's header row and the **Coverage** synopsis."""
    m = missing_in("SKILL.md", ["**Steps 3 to 6 are each done by their document, read in full when the step starts.**",
                                "a step done from that line alone is not done."])
    m += missing_in("reference/CURATING.md", [REVIEW_HEADER, "A few lines under the table, headed **Coverage**:"])
    m += [d for d in STEP_DOCS if f"(reference/{d})" not in text("SKILL.md")]
    return not m, m or "phrases present"


def case_the_review_table_is_curatings():
    """SKILL.md: every paragraph or table row naming the review table names `CURATING.md` too;
    step 6 has it read before the table is drawn; step 5 ends with every source settled."""
    raw = (ROOT / "SKILL.md").read_text(encoding="utf-8")
    parts = []
    for block in raw.split("\n\n"):
        parts += block.splitlines() if block.lstrip().startswith("|") else [block]
    loose = [" ".join(p.split())[:80] for p in parts if "review table" in p and "CURATING.md" not in p]
    m = missing_in("SKILL.md", ["**Read `CURATING.md` in full before drawing the review table.**",
                                "**Step 5 ends when every source carries the status and note `ACCESS.md` gives it.**",
                                "No source is left to fetch after the review; step 6 starts only then."])
    return not loose and not m, (loose + m) or "every mention linked"


def case_access_looks_up_open_copies():
    """ACCESS.md: each source's open copies are looked up in an index that lists them before the
    ladder is climbed, each counting at its rung; a mirror's server error sends it to the other."""
    m = missing_in("reference/ACCESS.md", [
        "**Look up each source's open copies first**",
        "OpenAlex's `open_access` and the `locations` it marks `is_oa`, or Unpaywall's `oa_locations`",
        "A source is closed only where neither that lookup nor the PMC mirror holds a copy.",
        "| `5xx` from a mirror | the mirror failed, not the document | the other mirror (Europe PMC or NCBI's PMC), then the next rung |"])
    return not m, m or "phrases present"


def case_the_openalex_key_is_offered_and_kept_private():
    """SKILL.md checks for the user's OpenAlex key file without reading it out and, where it is
    absent, says where a free key comes from and where to save it; SEARCHING.md passes the key read
    inside each OpenAlex request and never writes it anywhere, and says what to do when the shared
    budget is spent; ACCESS.md and CURATING.md say what the review table states when no index of
    open copies answers; the README lists the key as optional."""
    need = {"SKILL.md": ["**An OpenAlex API key, where the user has one.**",
                         "Check whether the key file `~/.config/openalex/api_key` exists and is not empty (`test -s`), without reading it out.",
                         "**https://openalex.org/settings/api**"],
            "reference/SEARCHING.md": ["## An OpenAlex API key",
                                       '`--data-urlencode "api_key=$(cat ~/.config/openalex/api_key)"`',
                                       "never write the key itself into a command, a file, the run's folder or a message, and send it nowhere but OpenAlex.",
                                       "A response saying that budget is spent means OpenAlex answers nothing more today"],
            "reference/ACCESS.md": ["**Where no index of open copies answers**",
                                    "nothing stands in for the lookup: a search index's own open-access flag is not it.",
                                    "`Open-copy lookup not run: <why>`"],
            "reference/CURATING.md": ["`Open-copy lookup not run: <why>`"],
            "README.md": ["**An OpenAlex API key, optional**, saved alone in `~/.config/openalex/api_key`."]}
    m = [(f, p) for f, ps in need.items() for p in missing_in(f, ps)]
    return not m, m or "phrases present"


def case_record_md_fixes_each_artifact_once():
    """reference/RECORD.md states every topic, property, value and column of the run's artifacts;
    the index's columns and the values are stated there and nowhere else in the skill."""
    rec = text("reference/RECORD.md")
    need = ["<account>_<role>_<short name>_<topic>_v<N>", "`<property>_csv`", "`sources_csv` and `coverage_csv`",
            "| Goal | `ResearchGoal` | `principal` | `goal` |",
            "| Source | `ScientificPublication`, as the importer's charter sets out | `importer` | `pub_<key>` | `identifier`, `source_kind`, `licence`, `retraction_status`, `access`; a `download` Content carrying its canonical location; where retrieved, a Content for the copy read, carrying that copy's location and `sha256`, or, for a file the user supplied, its name and `sha256` in `import_method` |",
            "| `importer` | `passages_<key>` | its publication by address, `@<name>`, in `import_method` |",
            "| `importer` | `table_<key>` | its publication by address, `@<name>`, in `import_method` |",
            "or `<scheme>:<id>` where the work has neither a DOI nor a PMID (`arxiv:2301.00001`)", "`data_<key>`", "`arg_<key>` | `clauses`, `genre: finding` |", "`corpus_index`"]
    need += [f"`{v}`" for vs in VALUES.values() for v in vs] + [f"`{c}`" for c in CLAUSES]
    need += [f"| `{c}` |" for c in INDEX_COLUMNS + COVERAGE_COLUMNS]
    m = [p for p in need if p not in rec]
    start = rec.find("**Table `sources`**")
    order = [rec.find(f"| `{c}` |", start) for c in INDEX_COLUMNS]
    if order != sorted(order):
        m.append("`sources` columns out of order")
    for path in ["SKILL.md", "README.md"] + [str(q.relative_to(ROOT)) for q in (ROOT / "reference").glob("*.md") if q.name != "RECORD.md"]:
        s = text(path)
        m += [f"{path}: {p}" for p in ["`independence_group`", "`expression_of_concern`", "`citation_only`", "`primary_research`"] if p in s]
    return not m, m or "stated once, in RECORD.md"


def case_traversing_runs_the_hop():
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
    m = [p for p in need if p not in t]
    if "Three directions" not in heads or "Running the hop" not in heads \
            or heads.index("Running the hop") != heads.index("Three directions") + 1:
        m.append(f"\"Running the hop\" right after \"Three directions\": {heads}")
    return not m, m or "phrases present"


def case_step_four_reads_the_hop():
    """SKILL.md, "Step 4 — Expand one hop": TRAVERSING.md read in full before the first citation
    call, and every work beyond the origins from the hop."""
    s = section("SKILL.md", "Step 4 — Expand one hop")
    m = [p for p in ["**Read `TRAVERSING.md` in full before the first citation call.**",
                     "Every work beyond the origins comes from that hop."] if p not in s]
    return not m, m or "stated"


def case_curating_note_names_the_link():
    """CURATING.md, the review table's Note: every row that is not an origin names its link."""
    m = missing_in("reference/CURATING.md", [
        "**Every row that is not an origin names, in its Note, the link that reached it**: \"backward from #2\", "
        "\"forward from #1\", \"co-cited with #1 and #3\", \"hub, cited by 3 origins\"."])
    return not m, m or "stated"


def case_access_respects_the_notice():
    """ACCESS.md: the notice's triage row, where the notice arrives, each source decided by its own
    response, a `5xx` from both mirrors, and "The line"."""
    m = missing_in("reference/ACCESS.md", [
        "| a mirror's copy carrying the publisher's notice that its full text may not be downloaded | the publisher has asked automated clients not to download the article | **abstract**, with the note \"free to read at PMC; the publisher restricts machine download; you can add your copy\"; the article's web page is not read in its place |",
        "**The publisher's notice arrives inside a successful response.**",
        "**Each source is decided by its own response.**",
        "A `5xx` from both mirrors sends a source with no notice down the ladder, as the server-error row sets out.",
        "or where the publisher's notice asks that the article not be downloaded."])
    p = "A publisher's notice that its article may not be downloaded is such a request, wherever it arrives."
    if p not in section("reference/ACCESS.md", "The line"):
        m.append(f"\"The line\": {p}")
    return not m, m or "phrases present"


def case_index_fields_come_with_their_documentation():
    """Every paragraph of a shipped document that names an index's field or filter also says to
    confirm it from the index's own documentation."""
    bad = []
    for path in ["SKILL.md"] + [f"reference/{p.name}" for p in sorted((ROOT / "reference").glob("*.md"))]:
        for para in re.split(r"\n\s*\n", (ROOT / path).read_text(encoding="utf-8")):
            named = [f for f in INDEX_FIELDS if f in para]
            if named and not re.search(r"(?:index's|its) own\s+documentation", para):
                bad.append(f"{path}: {named}")
    return not bad, bad or "each named with its documentation"


def case_reuse_sets_the_isolation_levels():
    """SKILL.md, "Where the corpus is published": "Reuse existing data?" sets the goal isolation
    levels of each call site, named and not restated; reuse is of chosen goals only."""
    m = missing_in("SKILL.md", [
        '**Then ask: "Reuse existing data?"**',
        "**No:** `curate_data.output` runs at **Open Read** and **Bounded Publish**.",
        "`curate_data.reuse` runs at **Open Read**, and `curate_data.output` at **Open Read** and **Captured Publish**.",
        "The user chooses at least one goal; a community alone is not a choice.",
        "`/symposium goal-chooser graph --skill symposium-curate-data --call-site curate_data.reuse`"])
    raw = (ROOT / "SKILL.md").read_text(encoding="utf-8")
    reqs = [json.loads(b) for b in re.findall(r"```json\n(.*?)```", raw, re.S)]
    reuse = [q for q in reqs if q.get("call_site") == "curate_data.reuse"]
    if len(reuse) != 1 or reuse[0].get("access") != "read" or reuse[0].get("goals_per_community") != "one_or_more":
        m.append(f"one read request for curate_data.reuse, one or more goals: {reuse}")
    return not m, m or "stated"


CASES = [
    ("the minimum Symposium version, and the boilerplate that checks it", case_the_minimum_symposium_version_and_its_check),
    ("the run is kept by Symposium's `run` commands, retention the defaults", case_run_is_kept_by_symposium),
    ("Symposium is found by invoking `/symposium --help`, before `run start`", case_symposium_is_found_by_invoking_it),
    ("the goal chooser is the only way to the community; its request has the fields the prose states", case_goal_chooser_is_the_only_way),
    ("a new community has an admin who gates and a member who publishes", case_new_community_has_admin_and_member),
    ("the goal, `serves_goals`, the names and the corpus index are stated", case_goal_and_corpus_index_are_stated),
    ("the documents hold no run-keeping, user contexts or gate of the skill's own", case_old_run_keeping_is_gone),
    ("the closing report names the goal and the corpus index", case_closing_report_names_the_goal_and_the_index),
    ("RECORD.md fixes every topic, property, value and column, each once", case_record_md_fixes_each_artifact_once),
    ("SKILL.md binds steps 3 to 6 to their documents; CURATING.md fixes the review table", case_steps_are_done_by_their_documents),
    ("SKILL.md names CURATING.md wherever it names the review table; step 5 ends settled", case_the_review_table_is_curatings),
    ("TRAVERSING.md runs the hop from a citation index, after \"Three directions\"", case_traversing_runs_the_hop),
    ("SKILL.md, step 4: every work beyond the origins comes from the hop", case_step_four_reads_the_hop),
    ("CURATING.md: each non-origin row's Note names the link that reached it", case_curating_note_names_the_link),
    ("ACCESS.md: the publisher's notice leaves a source at abstract; \"The line\" names it", case_access_respects_the_notice),
    ("ACCESS.md looks up each source's open copies first; a mirror's server error goes to the other", case_access_looks_up_open_copies),
    ("the user's OpenAlex key is offered, read inside each request and never written; a spent budget is said", case_the_openalex_key_is_offered_and_kept_private),
    ("an index's field is named only with its own documentation to confirm it", case_index_fields_come_with_their_documentation),
    ("\"Reuse existing data?\" sets the goal isolation levels; reuse is of chosen goals", case_reuse_sets_the_isolation_levels),
]


def main():
    bad = 0
    for label, case in CASES:
        ok, detail = case()
        bad += not ok
        print(f"  [{'ok ' if ok else 'BAD'}] {label}" + ("" if ok else f": {detail}"))
    print(f"\n  skill: {len(CASES) - bad}/{len(CASES)}")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
