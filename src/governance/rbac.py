"""Role-based views. AI drafts; humans approve. Never auto-decide employment."""

from __future__ import annotations

from copy import deepcopy
from functools import lru_cache

from src.settings import CONFIG_DIR
from src.utils import load_yaml

DISCLAIMER = (
    "Human-in-the-loop: this output is a draft recommendation for L&D use only. "
    "It must not auto-approve promotions, fail probation, or be used as the sole "
    "basis for employment decisions."
)


@lru_cache(maxsize=1)
def rbac_config() -> dict:
    return load_yaml(CONFIG_DIR / "rbac.yaml")


def filter_packet(packet: dict, role: str) -> dict:
    view = deepcopy(packet)
    if role == "employee":
        view.pop("interview_feedback", None)
        view.pop("feedback_360", None)
        view.pop("appraisals", None)
        if "schedule" in view:
            view["schedule"] = {
                "weekly_available_hours": view["schedule"].get("weekly_available_hours"),
                "events": [{"type": e.get("type"), "start": e.get("start"), "end": e.get("end")} for e in view["schedule"].get("events") or []],
            }
    elif role == "manager":
        if "feedback_360" in view:
            view["feedback_360"] = {**view["feedback_360"], "committee_raw_holdout": "[REDACTED]"}
        emp = view.get("employee") or {}
        emp.pop("national_id_aadhaar", None)
        emp.pop("pan", None)
    elif role == "sme_assessor":
        view.pop("interview_feedback", None)
        view.pop("appraisals", None)
        view.pop("schedule", None)
        view.pop("feedback_360", None)
    elif role == "ld_partner":
        emp = view.get("employee") or {}
        emp.pop("national_id_aadhaar", None)
        emp.pop("pan", None)
        if "schedule" in view:
            for ev in view["schedule"].get("events") or []:
                ev.pop("note", None)
    return view


def can_see_quarantine(role: str) -> bool:
    return role in {"ld_partner"}


def can_sign_off(role: str, evaluator_role: str) -> bool:
    return role == evaluator_role or role == "ld_partner"
