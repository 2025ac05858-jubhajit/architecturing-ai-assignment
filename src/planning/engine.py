"""Prerequisite-aware plan + evaluation criteria. Rules + retrieval; optional LLM prose."""

from __future__ import annotations

from collections import defaultdict, deque

from src.governance.rbac import DISCLAIMER
from src.planning.llm import maybe_rewrite
from src.settings import CATALOGUE_VERSION, CONFIG_DIR, FEATURE_DEF_VERSION, RULE_PROMPT_VERSION
from src.store.vector_store import VectorStore
from src.utils import load_yaml, sha256_obj


def load_catalogue() -> dict:
    return load_yaml(CONFIG_DIR / "catalogues" / "learning_modules.yaml")


def load_rubrics() -> dict:
    return load_yaml(CONFIG_DIR / "catalogues" / "rubrics.yaml")


def _topo_sort(modules: list[dict]) -> list[dict]:
    by_id = {m["id"]: m for m in modules}
    incoming = defaultdict(int)
    edges = defaultdict(list)
    selected = set(by_id)
    for mod in modules:
        for pre in mod.get("prerequisites") or []:
            if pre in selected:
                edges[pre].append(mod["id"])
                incoming[mod["id"]] += 1
    queue = deque(sorted(m["id"] for m in modules if incoming[m["id"]] == 0))
    ordered = []
    while queue:
        nid = queue.popleft()
        ordered.append(by_id[nid])
        for nxt in edges[nid]:
            incoming[nxt] -= 1
            if incoming[nxt] == 0:
                queue.append(nxt)
    leftover = [m for m in modules if m not in ordered]
    return ordered + leftover


def _longest_path(modules: list[dict]) -> int:
    by_id = {m["id"]: m for m in modules}
    memo: dict[str, int] = {}

    def depth(mid: str) -> int:
        if mid in memo:
            return memo[mid]
        pres = [p for p in (by_id.get(mid, {}).get("prerequisites") or []) if p in by_id]
        memo[mid] = 1 + (max((depth(p) for p in pres), default=0))
        return memo[mid]

    return max((depth(m["id"]) for m in modules), default=0)


def select_modules(track: str, gap_skills: list[str], vector_store: VectorStore | None, limit: int = 7) -> list[dict]:
    catalogue = load_catalogue()["modules"]
    eligible = [m for m in catalogue if track in m.get("track", [])]
    # Always include DPDP module
    must = [m for m in catalogue if m["id"] == "MOD-COM-401"]
    scored = []
    gap = set(gap_skills)
    query = " ".join(gap_skills) + f" {track}"
    retrieved_ids = set()
    if vector_store is not None:
        hits = vector_store.query("modules", query, k=8)
        retrieved_ids = {h["id"] for h in hits}
    for mod in eligible:
        cover = len(set(mod.get("skills") or []) & gap)
        retrieval_boost = 0.35 if mod["id"] in retrieved_ids else 0.0
        score = cover + retrieval_boost + (0.1 if track in mod["track"] else 0)
        if cover > 0 or mod["id"] == "MOD-COM-401":
            scored.append((score, mod))
    scored.sort(key=lambda x: (-x[0], x[1]["id"]))
    chosen = []
    seen = set()
    for _, mod in scored:
        if mod["id"] in seen:
            continue
        chosen.append(mod)
        seen.add(mod["id"])
        if len(chosen) >= limit:
            break
    for mod in must:
        if mod["id"] not in seen:
            chosen.append(mod)
    # Pull prerequisites if missing
    by_all = {m["id"]: m for m in catalogue}
    added = True
    while added:
        added = False
        have = {m["id"] for m in chosen}
        for mod in list(chosen):
            for pre in mod.get("prerequisites") or []:
                if pre not in have and pre in by_all:
                    chosen.append(by_all[pre])
                    added = True
                    have.add(pre)
    return _topo_sort(chosen)


def generate_plan(packet: dict, feature_row: dict, vector_store: VectorStore | None, weekly_hours: float | None = None) -> dict:
    employee = packet["employee"]
    track = employee["track"]
    hours = weekly_hours if weekly_hours is not None else feature_row["features"]["weekly_available_learning_hours"]
    hours = max(0.5, float(hours) or 0.5)
    modules = select_modules(track, feature_row.get("gap_skills") or [], vector_store)
    rubrics = {r["id"]: r for r in load_rubrics()["rubrics"]}
    items = []
    cursor_hours = 0.0
    week = 1
    for mod in modules:
        dur = float(mod["duration_hours"])
        start_week = week
        # pack into weeks
        remaining = dur
        while remaining > 0:
            room = hours - (cursor_hours if week == start_week else 0)
            if room <= 0:
                week += 1
                cursor_hours = 0
                start_week = week
                continue
            take = min(remaining, hours if cursor_hours == 0 else max(0.0, hours - cursor_hours))
            if take <= 0:
                week += 1
                cursor_hours = 0
                continue
            remaining -= take
            cursor_hours += take
            if cursor_hours >= hours - 1e-6:
                cursor_hours = 0
                if remaining > 0:
                    week += 1
        end_week = week
        rubric = rubrics.get(mod["rubric_id"], {})
        items.append(
            {
                "module_id": mod["id"],
                "title": mod["title"],
                "skills": mod["skills"],
                "duration_hours": dur,
                "prerequisites": mod.get("prerequisites") or [],
                "start_week": start_week,
                "end_week": end_week,
                "evaluation": {
                    "task": mod["eval_task"],
                    "rubric_id": mod["rubric_id"],
                    "rubric_title": rubric.get("title"),
                    "criteria": rubric.get("criteria"),
                    "pass_threshold": mod["pass_threshold"],
                    "reviewer_role": mod["evaluator_role"],
                    "sign_off": "pending_human",
                },
            }
        )
        if cursor_hours == 0:
            week = end_week + 1
        else:
            week = end_week
    depth = _longest_path(modules)
    feature_row["features"]["prerequisite_depth"] = float(depth)
    narrative = _draft_narrative(employee, track, feature_row, items, hours)
    prose, backend = maybe_rewrite(narrative)
    plan = {
        "employee_id": employee["employee_id"],
        "full_name": employee["full_name"],
        "track": track,
        "status": "draft_pending_human_review",
        "disclaimer": DISCLAIMER,
        "weekly_available_hours": hours,
        "total_hours": sum(i["duration_hours"] for i in items),
        "span_weeks": max((i["end_week"] for i in items), default=0),
        "items": items,
        "narrative": prose,
        "narrative_backend": backend,
        "gap_skills": feature_row.get("gap_skills"),
        "feature_def_version": FEATURE_DEF_VERSION,
        "rule_prompt_version": RULE_PROMPT_VERSION,
        "catalogue_version": CATALOGUE_VERSION,
        "dataset_hash": packet.get("content_hash"),
        "must_not_do": [
            "auto_approve_promotion",
            "auto_fail_probation",
            "use_as_sole_employment_decision",
        ],
    }
    plan["plan_id"] = f"PLAN-{employee['employee_id']}-v1"
    plan["version"] = 1
    plan["content_hash"] = sha256_obj({k: plan[k] for k in plan if k != "content_hash"})
    return plan


def _draft_narrative(employee: dict, track: str, feature_row: dict, items: list, hours: float) -> str:
    titles = "; ".join(f"{i['title']} (week {i['start_week']}-{i['end_week']})" for i in items)
    gaps = ", ".join(feature_row.get("gap_skills") or []) or "none listed"
    return (
        f"Draft {track} learning plan for {employee['full_name']} ({employee['employee_id']}). "
        f"Priority skill gaps: {gaps}. Nominal learning capacity is {hours} hours/week. "
        f"Ordered modules: {titles}. Each module has a practical evaluation task, rubric threshold, "
        f"and a human reviewer. This is a recommendation only."
    )
