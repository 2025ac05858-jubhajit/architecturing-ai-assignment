"""Automated validation before a record may enter the feature pipeline."""

from __future__ import annotations

from datetime import datetime, timezone
from functools import lru_cache

from src.quality.pii import detect_pii, mask_payload
from src.settings import CONFIG_DIR, CURRENT_RUBRIC_VERSION
from src.utils import json_dumps, load_yaml, parse_ts

ERROR = "error"
WARNING = "warning"


@lru_cache(maxsize=1)
def gate_config() -> dict:
    return load_yaml(CONFIG_DIR / "quality_gates.yaml")


def _issue(check: str, severity: str, message: str, extra: dict | None = None) -> dict:
    item = {"check": check, "severity": severity, "message": message}
    if extra:
        item["extra"] = extra
    return item


def _blob(packet: dict) -> str:
    return json_dumps(packet)


def validate_packet(packet: dict) -> dict:
    """Return a gate result with status pass|quarantine."""
    cfg = gate_config()
    issues: list[dict] = []
    employee = packet.get("employee") or {}
    jd = packet.get("jd") or packet.get("target_jd") or {}
    schedule = packet.get("schedule") or {}
    interview = packet.get("interview_feedback") or {}
    track = employee.get("track")

    # Schema / mandatory employee fields
    for field in cfg["mandatory_fields"]["employee"]:
        if not employee.get(field):
            issues.append(_issue("schema", ERROR, f"Missing mandatory employee field: {field}"))

    if not employee.get("consent_learning_data"):
        issues.append(_issue("schema", ERROR, "Learning-data consent is false or missing (DPDP purpose limitation)."))

    # JD schema
    for field in cfg["mandatory_fields"]["role_profile"]:
        if not jd.get(field):
            issues.append(_issue("jd_version_freshness" if field == "jd_version" else "schema", ERROR, f"JD missing {field}"))

    published = parse_ts(jd.get("published_ts"))
    as_of = parse_ts(employee.get("as_of_ts")) or datetime.now(timezone.utc)
    if jd.get("jd_version") and published:
        age_days = (as_of.replace(tzinfo=as_of.tzinfo or timezone.utc) - published).days
        if age_days > cfg["freshness"]["max_jd_age_days"]:
            issues.append(_issue("jd_version_freshness", ERROR, f"JD is {age_days} days old (max {cfg['freshness']['max_jd_age_days']})."))
    elif jd.get("jd_version") and not published:
        issues.append(_issue("jd_version_freshness", ERROR, "JD version present but published_ts missing; freshness cannot be proven."))

    # Rubric freshness if declared on the packet/schedule
    declared_rubric = schedule.get("rubric_version_declared") or packet.get("rubric_version")
    if declared_rubric and declared_rubric != CURRENT_RUBRIC_VERSION:
        issues.append(
            _issue(
                "rubric_version_freshness",
                ERROR,
                f"Declared rubric {declared_rubric} is stale; current is {CURRENT_RUBRIC_VERSION}.",
            )
        )

    # Schedule feed
    if not schedule:
        issues.append(_issue("missing_schedule", ERROR, "Schedule feed missing."))
    else:
        if schedule.get("weekly_available_hours") is None:
            issues.append(_issue("missing_schedule", ERROR, "weekly_available_hours missing."))
        if schedule.get("events") is None:
            issues.append(_issue("missing_schedule", ERROR, "schedule.events missing."))

        leave = schedule.get("leave") or []
        hours = float(schedule.get("weekly_available_hours") or 0)
        leave_impact = sum(float(item.get("hours_impact") or 0) for item in leave)
        if leave and hours >= 6 and leave_impact >= hours:
            issues.append(
                _issue(
                    "contradictory_capacity",
                    ERROR,
                    "Approved leave fully consumes the week but weekly_available_hours still claims high capacity.",
                    extra={"hours": hours, "leave_impact": leave_impact},
                )
            )

    # Feedback conflict (interview or 360 text)
    positives = " ".join(interview.get("positives") or []).lower()
    gaps = " ".join(interview.get("areas_of_improvement") or []).lower()
    pos_hits = [c for c in cfg["conflict"]["positive_cues"] if c in positives]
    neg_hits = [c for c in cfg["conflict"]["negative_cues"] if c in gaps]
    if pos_hits and neg_hits:
        issues.append(
            _issue(
                "feedback_conflict",
                ERROR,
                "Sharp conflict in the same interview cycle (positive vs not-ready language).",
                extra={"positive_cues": pos_hits, "negative_cues": neg_hits},
            )
        )

    # PII in the raw packet (email on employee master is allowed if we mask; national IDs are not)
    raw_text = _blob(packet)
    pii_hits = detect_pii(raw_text)
    sensitive = [h for h in pii_hits if h["type"] in {"aadhaar", "pan", "phone"}]
    # Employee emails are expected; still mask them on promote. National IDs / phones in notes => quarantine.
    if sensitive:
        issues.append(
            _issue(
                "pii_unmasked",
                ERROR,
                "Sensitive PII detected (Aadhaar/PAN/phone). Record must be quarantined under DPDP minimisation.",
                extra={"types": sorted({h['type'] for h in sensitive}), "count": len(sensitive)},
            )
        )
    if employee.get("national_id_aadhaar") or employee.get("pan"):
        if not any(i["check"] == "pii_unmasked" for i in issues):
            issues.append(_issue("pii_unmasked", ERROR, "National ID fields present on employee record."))

    if track in {"onboarding", "promotion", "poc_shift"} and not packet.get("documents"):
        # documents optional; Week-1 expected for onboarding after joining
        pass

    errors = [i for i in issues if i["severity"] == ERROR]
    masked, mask_hits = mask_payload(packet)
    status = "quarantine" if errors else "pass"
    return {
        "employee_id": employee.get("employee_id"),
        "track": track,
        "status": status,
        "issues": issues,
        "error_count": len(errors),
        "warning_count": len(issues) - len(errors),
        "pii_hits_masked_on_copy": mask_hits,
        "masked_packet": masked,
        "gate_version": cfg["version"],
    }
