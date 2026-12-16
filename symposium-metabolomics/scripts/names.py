"""An artifact's identity, read as reference/RECORD.md ("Names") sets it out: the goal it serves,
and its topic, the whole of its name `<account>_<role>_<goal short name>_<topic>_v<N>` after the
first `_<goal short name>_` and before `_v<N>`, under the short name of that goal. The skill's
scripts and its rehearsal find every artifact this way, so a topic is never taken for another
whose name contains it (`data_pattern_scan` for `pointer_data_pattern_scan`, `report` for
`source_<key>_case_report`), and an artifact of one goal is never read as another's, whatever
their short names share.

A run's own short name is `goal_short_name_default` in its `publishing.json`, from `publishing
start`; its goal is `published_goal_name` there, once the goal is accepted. Standard library only.
"""

from __future__ import annotations

import json
import re
from pathlib import Path


def topic(name: str, short: str) -> str | None:
    """The topic of `<account>_<role>_<short>_<topic>_v<N>`: the whole of the name after the first
    `_<short>_` and before `_v<N>`; None where the name does not carry `short`. The account and the
    role are fixed words, and the topic's key is chosen, so only the topic can repeat the short
    name's words: the first `_<short>_` is the goal's."""
    if not (isinstance(name, str) and isinstance(short, str) and short):
        return None
    m = re.fullmatch(r"[^_].*?_" + re.escape(short) + r"_(.+)_v\d+", name)
    return m.group(1) if m else None


def version(name: str) -> int:
    """The `<N>` of a name's `_v<N>`; 0 where it has none."""
    m = re.search(r"_v(\d+)$", name or "")
    return int(m.group(1)) if m else 0


def identity(artifact: dict, shorts: dict) -> tuple[str, str] | None:
    """(goal, topic) of an artifact, `{"artifact": {...}}` or its header: the one goal its
    `serves_goals` names, and its topic under that goal's short name, from `shorts` (goal name ->
    short name). A goal names itself. None where it names no goal, more than one, or one not in
    `shorts`, or where its name does not carry that goal's short name."""
    a = artifact.get("artifact", artifact) if isinstance(artifact, dict) else {}
    name = str(a.get("name") or "")
    if a.get("type") == "ResearchGoal":
        goals = [name]
    else:
        served = a.get("serves_goals")
        goals = [str(g).lstrip("@") for g in served] if isinstance(served, list) else []
    if len(goals) != 1 or goals[0] not in shorts:
        return None
    t = topic(name, shorts[goals[0]])
    return (goals[0], t) if t else None


def run_goal(run: Path) -> tuple[str | None, str] | None:
    """(goal, short name) of the run in folder `run`, from its `publishing.json`: the short name,
    `goal_short_name_default`, is there from `publishing start`; the goal, `published_goal_name`,
    once the goal is accepted, and None until then. None where there is no short name."""
    try:
        state = json.loads((Path(run) / "publishing.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(state, dict):
        return None
    goal, short = state.get("published_goal_name"), state.get("goal_short_name_default")
    if not (isinstance(short, str) and short):
        return None
    return (goal if isinstance(goal, str) and goal else None), short
