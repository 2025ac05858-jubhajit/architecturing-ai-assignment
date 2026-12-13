"""Shared transformation logic for batch (offline) and on-demand (online) serving.

Point-in-time correctness: only events with event_ts <= as_of_ts are used.
Leakage: promotion_outcome, poc_success, probation_result, post_training_score,
and committee_decision are stripped before scoring.
Fairness: approved leave and rotational shifts affect capacity features only.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

from src.features.skills import extract_skills, normalise_skill
from src.settings import CONFIG_DIR, FEATURE_DEF_VERSION, LEAKAGE_EXCLUDED_FIELDS
from src.store.vector_store import VectorStore
from src.utils import load_yaml, parse_ts

RATING_MAP = {"exceeds": 4.0, "meets": 3.0, "developing": 2.0, "below": 1.0}
LEVEL_MAP = {"developing": 1, "independent": 2, "leads others": 3, "sets direction": 4}
HIGH_LOAD = {"release", "audit", "travel", "poc_demo"}
POS_WEIGHT = {"excellent": 0.15, "strong": 0.1, "outstanding": 0.15, "solid": 0.08}
GAP_WEIGHT = {"limited": 0.1, "no ": 0.12, "has not": 0.12, "thin": 0.1, "soft": 0.08}


def _strip_leakage(packet: dict) -> dict:
    """Defensive copy: drop outcome fields even if a producer attached them."""
    def drop(node):
        if isinstance(node, dict):
            return {k: drop(v) for k, v in node.items() if k not in LEAKAGE_EXCLUDED_FIELDS}
        if isinstance(node, list):
            return [drop(x) for x in node]
        return node

    return drop(packet)


def _as_of(packet: dict) -> datetime:
    return parse_ts((packet.get("employee") or {}).get("as_of_ts")) or datetime.now(timezone.utc)


def _event_ok(ts_value: str | None, as_of: datetime) -> bool:
    ts = parse_ts(ts_value)
    if ts is None:
        return True
    if ts.tzinfo is None:
        ts = ts.replace(tzinfo=as_of.tzinfo or timezone.utc)
    if as_of.tzinfo is None:
        as_of = as_of.replace(tzinfo=timezone.utc)
    return ts <= as_of


def _jaccard(a: set[str], b: set[str]) -> float:
    if not a and not b:
        return 0.0
    return len(a & b) / len(a | b)


def _skill_set(values) -> set[str]:
    return {normalise_skill(s) for s in (values or []) if s}


def _days_to(deadline: str | None, as_of: datetime) -> float:
    if not deadline:
        return 90.0
    try:
        target = date.fromisoformat(deadline[:10])
    except ValueError:
        return 90.0
    return max(0.0, (target - as_of.date()).days)


def compute_features(packet: dict, vector_store: VectorStore | None = None, as_of_ts: str | None = None) -> dict:
    """Offline and online entry point. Do not fork this function per run-mode."""
    clean = _strip_leakage(packet)
    employee = clean.get("employee") or {}
    as_of = parse_ts(as_of_ts) if as_of_ts else _as_of(clean)
    track = employee.get("track")
    jd = clean.get("jd") or clean.get("target_jd") or clean.get("current_jd") or {}
    resume = clean.get("resume") or {}
    interview = clean.get("interview_feedback") or {}
    appraisals = clean.get("appraisals") or {}
    fb360 = clean.get("feedback_360") or {}
    schedule = clean.get("schedule") or {}
    poc = clean.get("poc_brief") or {}
    week1 = clean.get("week1_unsaid_notes") or {}
    current_jd = clean.get("current_jd") or {}

    if resume and not _event_ok(resume.get("event_ts"), as_of):
        resume = {}
    if interview and not _event_ok(interview.get("event_ts"), as_of):
        interview = {}
    if week1 and not _event_ok(week1.get("event_ts"), as_of):
        week1 = {}

    resume_skills = _skill_set(resume.get("skills"))
    jd_skills = _skill_set(jd.get("required_skills"))
    current_stack = _skill_set(employee.get("current_stack"))
    if current_jd:
        current_stack |= _skill_set(current_jd.get("required_skills"))

    unsaid_skills = _skill_set(week1.get("skills"))
    if poc:
        unsaid_skills |= _skill_set(poc.get("skills"))
        meta = poc.get("metadata") or {}
        if meta.get("target_stack"):
            unsaid_skills |= _skill_set(meta["target_stack"].replace(",", " ").split())

    resume_text = resume.get("text") or " ".join(resume_skills)
    jd_text = jd.get("text") or " ".join(jd_skills)
    overlap = 0.0
    if vector_store is not None and resume_text and jd_text:
        overlap = vector_store.cosine(resume_text, jd_text)

    positives = " ".join(interview.get("positives") or []).lower()
    gaps = " ".join(interview.get("areas_of_improvement") or []).lower()
    strength = min(1.0, len(interview.get("positives") or []) * 0.2 + sum(w for k, w in POS_WEIGHT.items() if k in positives))
    gap_sev = min(1.0, len(interview.get("areas_of_improvement") or []) * 0.25 + sum(w for k, w in GAP_WEIGHT.items() if k in gaps))

    recon = clean.get("unsaid_reconciliation") or {}
    week1_delta = float(recon.get("delta_ratio") or 0.0)
    if not week1_delta and unsaid_skills:
        week1_delta = len(unsaid_skills - jd_skills) / max(1, len(unsaid_skills | jd_skills))

    matrix = load_yaml(CONFIG_DIR / "catalogues" / "competency_matrix.yaml")
    target_levels = matrix["roles"].get("tech_lead" if track == "promotion" else "senior_engineer", {})
    observed: dict[str, float] = {}
    for cycle in appraisals.get("cycles") or []:
        if not _event_ok(cycle.get("cycle_end"), as_of):
            continue
        # Appraisals inform delivery/design; they do not include future promotion outcome.
        if cycle.get("rating_numeric", 0) >= 4:
            observed["delivery-ownership"] = max(observed.get("delivery-ownership", 0), 2.5)
            observed["system-design"] = max(observed.get("system-design", 0), 2.5)
        else:
            observed["delivery-ownership"] = max(observed.get("delivery-ownership", 0), 2.0)
    for item in fb360.get("items") or []:
        if not _event_ok(fb360.get("event_ts"), as_of):
            break
        for comp, lvl in (item.get("competencies") or {}).items():
            observed[comp] = max(observed.get(comp, 0), float(lvl))
    if track == "promotion" and target_levels:
        gaps_levels = [max(0.0, float(target) - float(observed.get(comp, 0))) for comp, target in target_levels.items()]
        promotion_gap = sum(gaps_levels) / len(gaps_levels)
        promotion_gap = min(1.0, promotion_gap / 3.0)
    else:
        promotion_gap = 0.0

    ratings = [c["rating_numeric"] for c in (appraisals.get("cycles") or []) if _event_ok(c.get("cycle_end"), as_of)]
    appraisal_avg = sum(ratings) / len(ratings) if ratings else 0.0

    target_stack = set()
    if track == "poc_shift":
        target_stack = unsaid_skills or extract_skills((poc.get("text") or ""))
        # current frontend skills should not count as missing target
        target_stack -= current_stack
    stack_delta = sorted(target_stack - current_stack) if track == "poc_shift" else sorted(jd_skills - (resume_skills | current_stack | unsaid_skills))
    if track == "onboarding":
        stack_delta = sorted((jd_skills | unsaid_skills) - resume_skills - current_stack)

    deadline = (poc.get("metadata") or {}).get("deadline") or schedule.get("deadline")
    days = _days_to(deadline, as_of)
    ramp = min(1.0, (len(stack_delta) / max(1.0, days) * 7.0)) if track == "poc_shift" else min(1.0, len(stack_delta) / 8.0)

    base_hours = float(schedule.get("weekly_available_hours") or 0)
    leave_hours = 0.0
    high_load = 0
    for ev in schedule.get("events") or []:
        if ev.get("type") in HIGH_LOAD:
            high_load = 1
            # known future calendar inputs are allowed (declared schedule, not outcomes)
            leave_hours += float(ev.get("hours_impact") or 0) * 0.15
    for lv in schedule.get("leave") or []:
        leave_hours += float(lv.get("hours_impact") or 0)
    weekly = max(0.0, base_hours - min(leave_hours, base_hours))
    # Fairness: rotational shift is a capacity modifier, never a fitment penalty
    if schedule.get("shift_pattern") == "rotational":
        weekly = max(0.0, weekly * 0.75)

    features = {
        "resume_jd_jaccard": round(_jaccard(resume_skills, jd_skills), 4),
        "resume_jd_overlap_score": round(float(overlap), 4),
        "interview_strength_score": round(strength, 4),
        "interview_gap_severity": round(gap_sev, 4),
        "week1_unsaid_delta": round(week1_delta, 4),
        "promotion_readiness_gap": round(promotion_gap, 4),
        "appraisal_strength_avg": round(appraisal_avg, 4),
        "stack_delta_count": float(len(stack_delta)),
        "stack_ramp_urgency": round(ramp, 4),
        "weekly_available_learning_hours": round(weekly, 4),
        "upcoming_high_load_flag": float(high_load),
        "leave_adjusted_capacity": round(weekly / 6.0, 4) if weekly else 0.0,
        "days_to_deadline": float(days if track == "poc_shift" else 90),
        "prerequisite_depth": 0.0,  # filled after plan selection
    }
    gap_skills = sorted((jd_skills | unsaid_skills | target_stack) - resume_skills - current_stack)
    if track == "promotion":
        gap_skills = sorted({c for c, lvl in target_levels.items() if observed.get(c, 0) < lvl})
    return {
        "employee_id": employee.get("employee_id"),
        "track": track,
        "as_of_ts": employee.get("as_of_ts"),
        "feature_def_version": FEATURE_DEF_VERSION,
        "features": features,
        "gap_skills": gap_skills,
        "stack_delta": stack_delta,
        "leakage_fields_stripped": sorted(LEAKAGE_EXCLUDED_FIELDS),
        "fairness_note": "Leave/shift adjusted capacity only; fitment scores unchanged.",
        "skew_note": "Same compute_features() for batch and on-demand.",
    }


def persist_features(conn, feature_row: dict) -> None:
    import json

    as_of = feature_row["as_of_ts"]
    emp = feature_row["employee_id"]
    ver = feature_row["feature_def_version"]
    for name, value in feature_row["features"].items():
        conn.execute(
            """INSERT OR REPLACE INTO feature_values
               (employee_id, feature_name, feature_value, as_of_ts, feature_def_version, sources)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (emp, name, float(value), as_of, ver, json.dumps({"gap_skills": feature_row.get("gap_skills")})),
        )
    conn.commit()
