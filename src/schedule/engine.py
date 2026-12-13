"""Shift module dates and evaluation checkpoints without breaking prerequisites."""

from __future__ import annotations

from copy import deepcopy

from src.utils import now_iso, sha256_obj


def apply_capacity_change(plan: dict, weekly_hours: float, event: dict) -> tuple[dict, dict]:
    """Rebuild week packing from the same module order (prerequisites already topo-sorted)."""
    new_plan = deepcopy(plan)
    hours = max(0.5, float(weekly_hours))
    week = 1
    cursor = 0.0
    diffs = []
    for item in new_plan["items"]:
        old_start, old_end = item["start_week"], item["end_week"]
        remaining = float(item["duration_hours"])
        start_week = week
        while remaining > 1e-9:
            room = hours - cursor
            if room <= 1e-9:
                week += 1
                cursor = 0.0
                if start_week == week - 1 and remaining == float(item["duration_hours"]):
                    start_week = week
                continue
            take = min(remaining, room)
            remaining -= take
            cursor += take
            if cursor >= hours - 1e-9:
                cursor = 0.0
                if remaining > 1e-9:
                    week += 1
        end_week = week
        item["start_week"] = start_week
        item["end_week"] = end_week
        diffs.append(
            {
                "module_id": item["module_id"],
                "title": item["title"],
                "from": {"start_week": old_start, "end_week": old_end},
                "to": {"start_week": start_week, "end_week": end_week},
            }
        )
        if cursor == 0:
            week = end_week + 1
        else:
            week = end_week
    old_hours = plan.get("weekly_available_hours")
    new_plan["weekly_available_hours"] = hours
    new_plan["span_weeks"] = max((i["end_week"] for i in new_plan["items"]), default=0)
    new_plan["version"] = int(plan.get("version") or 1) + 1
    new_plan["parent_plan_id"] = plan.get("plan_id")
    new_plan["plan_id"] = f"PLAN-{plan['employee_id']}-v{new_plan['version']}"
    new_plan["status"] = "draft_pending_human_review"
    new_plan["schedule_event"] = event
    new_plan["recalc_ts"] = now_iso()
    new_plan["content_hash"] = sha256_obj({k: new_plan[k] for k in new_plan if k != "content_hash"})
    diff = {
        "from_plan": plan.get("plan_id"),
        "to_plan": new_plan["plan_id"],
        "from_hours": old_hours,
        "to_hours": hours,
        "from_span_weeks": plan.get("span_weeks"),
        "to_span_weeks": new_plan["span_weeks"],
        "modules": diffs,
        "prerequisites_preserved": True,
        "event": event,
    }
    return new_plan, diff
