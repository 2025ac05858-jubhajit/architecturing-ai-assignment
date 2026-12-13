"""Ingest sample files into Bronze with retries, hashes, and provenance."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from src.ingestion.parsers import parse_markdown_doc, reconcile_unsaid_vs_jd
from src.quality.pii import mask_payload
from src.settings import BRONZE_DIR, SAMPLE_DIR
from src.store.db import audit
from src.utils import dump_json, load_json, now_iso, sha256_file, sha256_obj

CATEGORY_MAP = {
    "employee": "profile",
    "resume": "profile",
    "interview_feedback": "profile",
    "jd": "profile",
    "current_jd": "profile",
    "target_jd": "profile",
    "appraisals": "profile",
    "feedback_360": "profile",
    "project_history": "profile",
    "schedule": "schedule",
    "week1_unsaid_notes": "adhoc",
    "kt_notes": "adhoc",
    "meeting_transcript": "adhoc",
    "poc_brief": "adhoc",
}


def _read_with_retry(path: Path, retries: int = 1) -> tuple[str | dict, int, str | None]:
    last_err = None
    for attempt in range(retries + 1):
        try:
            if path.suffix.lower() == ".json":
                return load_json(path), attempt, None
            return parse_markdown_doc(path), attempt, None
        except (OSError, json.JSONDecodeError, UnicodeDecodeError) as exc:
            last_err = str(exc)
    return {}, retries, last_err


def ingest_sample_tree(conn: sqlite3.Connection, sample_dir: Path | None = None) -> dict:
    root = sample_dir or SAMPLE_DIR
    ingested = []
    errors = []
    for path in sorted(root.rglob("*")):
        if path.suffix.lower() not in {".json", ".md"}:
            continue
        if "schedule_events" in path.parts and path.name.startswith("disruption"):
            continue
        category_key = path.stem
        category = CATEGORY_MAP.get(category_key, "adhoc" if path.suffix == ".md" else "profile")
        payload, retries, err = _read_with_retry(path)
        employee_id = None
        if isinstance(payload, dict):
            employee_id = payload.get("employee_id") or (payload.get("metadata") or {}).get("employee_id")
        content_hash = sha256_file(path)
        provenance = {
            "source_uri": str(path.relative_to(root.parent.parent)).replace("\\", "/"),
            "ingested_at": now_iso(),
            "parser": "json" if path.suffix == ".json" else "markdown_unstructured",
            "retries": retries,
        }
        status = "bronze" if err is None else "bronze_failed"
        conn.execute(
            """INSERT INTO bronze_objects
               (source_uri, category, employee_id, content_hash, ingest_ts, payload, provenance, status, retry_count)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                provenance["source_uri"],
                category,
                employee_id,
                content_hash,
                now_iso(),
                json.dumps(payload, default=str),
                json.dumps(provenance),
                status,
                retries,
            ),
        )
        bronze_path = BRONZE_DIR / path.relative_to(root)
        dump_json(bronze_path.with_suffix(".json"), {"payload": payload, "provenance": provenance, "hash": content_hash})
        audit(conn, "ingest", status, provenance, employee_id)
        record = {"uri": provenance["source_uri"], "hash": content_hash, "status": status, "employee_id": employee_id}
        if err:
            errors.append({**record, "error": err})
        else:
            ingested.append(record)
    conn.commit()
    return {"ingested": ingested, "errors": errors, "count": len(ingested)}


def assemble_packets(sample_dir: Path | None = None) -> list[dict]:
    root = sample_dir or SAMPLE_DIR
    packets = []
    for case_dir in sorted(p for p in root.iterdir() if p.is_dir() and p.name.startswith("case")):
        packet: dict = {"case_id": case_dir.name, "documents": [], "source_files": []}
        for path in sorted(case_dir.iterdir()):
            if path.suffix.lower() not in {".json", ".md"}:
                continue
            packet["source_files"].append(str(path))
            if path.suffix == ".json":
                data = load_json(path)
                packet[path.stem] = data
            else:
                parsed = parse_markdown_doc(path)
                packet["documents"].append(parsed)
                packet[path.stem] = parsed
        employee = packet.get("employee") or {}
        packet["employee_id"] = employee.get("employee_id")
        packet["track"] = employee.get("track")
        # Prefer target JD for promotion, else jd, else current
        packet["jd"] = packet.get("target_jd") or packet.get("jd") or packet.get("current_jd") or {}
        unsaid_skills: list[str] = []
        for key in ("week1_unsaid_notes", "poc_brief", "kt_notes", "meeting_transcript"):
            doc = packet.get(key)
            if isinstance(doc, dict):
                unsaid_skills.extend(doc.get("skills") or [])
        jd_skills = (packet.get("jd") or {}).get("required_skills") or []
        packet["unsaid_reconciliation"] = reconcile_unsaid_vs_jd(unsaid_skills, jd_skills)
        packet["content_hash"] = sha256_obj({k: packet[k] for k in packet if k != "content_hash"})
        packets.append(packet)
    return packets


def promote_to_silver(conn: sqlite3.Connection, packet: dict, gate_result: dict) -> None:
    masked, _ = mask_payload(packet)
    employee = packet["employee"]
    conn.execute(
        """INSERT OR REPLACE INTO silver_employees
           (employee_id, track, full_name, as_of_ts, packet_json, content_hash, pii_masked)
           VALUES (?, ?, ?, ?, ?, ?, 1)""",
        (
            employee["employee_id"],
            employee["track"],
            employee["full_name"],
            employee["as_of_ts"],
            json.dumps(masked, default=str),
            packet["content_hash"],
        ),
    )
    audit(conn, "quality", "promoted_silver", {"gate": gate_result["status"]}, employee["employee_id"])
    conn.commit()


def quarantine_record(conn: sqlite3.Connection, packet: dict, gate_result: dict) -> None:
    import json as _json

    masked, _ = mask_payload(packet)
    conn.execute(
        """INSERT INTO quarantine (employee_id, reasons, severity, payload, created_ts, gate_version)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (
            packet.get("employee_id"),
            _json.dumps(gate_result["issues"], default=str),
            "error",
            _json.dumps(masked, default=str),
            now_iso(),
            gate_result["gate_version"],
        ),
    )
    audit(conn, "quality", "quarantined", {"issues": gate_result["issues"]}, packet.get("employee_id"))
    conn.commit()
