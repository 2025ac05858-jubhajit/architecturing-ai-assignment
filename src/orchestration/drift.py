"""Lightweight drift detectors. Alerts trigger review — they never auto-update promotion bars."""

from __future__ import annotations

import json
import sqlite3

from src.features.skills import extract_skills
from src.settings import CATALOGUE_VERSION, CURRENT_RUBRIC_VERSION
from src.utils import now_iso

KNOWN_STACKS = {
    "python", "kafka", "react", "aws-lambda", "bedrock", "postgresql", "jenkins",
}
PROMOTION_BAR_TERMS = {"people-leadership", "stakeholder-management", "mentoring"}


def scan_drift(conn: sqlite3.Connection, packets: list[dict], plans: list[dict]) -> list[dict]:
    alerts = []
    # JD skill tokens vs catalogue version pin
    for packet in packets:
        jd = packet.get("jd") or {}
        skills = set(jd.get("required_skills") or []) | extract_skills(jd.get("text") or "")
        unknown = sorted(s for s in skills if s not in KNOWN_STACKS and "-" not in s)
        # New tech in PoC briefs
        poc = packet.get("poc_brief") or {}
        poc_skills = set(poc.get("skills") or [])
        novel = sorted(poc_skills - KNOWN_STACKS)
        if novel:
            alerts.append(
                {
                    "signal": "new_stack_tokens",
                    "severity": "review",
                    "details": {
                        "employee_id": packet.get("employee_id"),
                        "tokens": novel,
                        "action": "Queue catalogue SME review. Do not auto-add promotion bars.",
                    },
                }
            )
        if packet.get("track") == "promotion":
            target = set((packet.get("target_jd") or packet.get("jd") or {}).get("required_skills") or [])
            missing_bar = sorted(PROMOTION_BAR_TERMS - target)
            extra_bar = sorted(target & {"people-leadership"} )
            if missing_bar:
                alerts.append(
                    {
                        "signal": "promotion_bar_keyword_drift",
                        "severity": "info",
                        "details": {
                            "missing_expected_terms": missing_bar,
                            "action": "L&D reviews JD vs competency matrix. No silent bar update.",
                        },
                    }
                )

    # Recurring timeline slippage: span expansion after recalc
    for plan in plans:
        if plan.get("version", 1) > 1 and plan.get("span_weeks", 0) > 12:
            alerts.append(
                {
                    "signal": "timeline_slippage",
                    "severity": "review",
                    "details": {
                        "plan_id": plan.get("plan_id"),
                        "span_weeks": plan.get("span_weeks"),
                        "action": "Manager + L&D to re-scope modules; do not silently drop evaluations.",
                    },
                }
            )

    alerts.append(
        {
            "signal": "catalogue_pin",
            "severity": "info",
            "details": {
                "catalogue_version": CATALOGUE_VERSION,
                "rubric_version": CURRENT_RUBRIC_VERSION,
                "action": "Pinned. Continual-learning trigger only — human must approve new versions.",
            },
        }
    )

    for alert in alerts:
        conn.execute(
            "INSERT INTO drift_alerts (ts, signal, severity, details) VALUES (?, ?, ?, ?)",
            (now_iso(), alert["signal"], alert["severity"], json.dumps(alert["details"], default=str)),
        )
    conn.commit()
    return alerts
