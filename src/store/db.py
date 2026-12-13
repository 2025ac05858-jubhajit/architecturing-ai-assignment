"""SQLite layout covering Bronze, Silver, OLTP plans, features, audit, versions."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from src.settings import SQLITE_PATH, ensure_output_dirs

SCHEMA = """
CREATE TABLE IF NOT EXISTS bronze_objects (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_uri TEXT NOT NULL,
    category TEXT NOT NULL,
    employee_id TEXT,
    content_hash TEXT NOT NULL,
    ingest_ts TEXT NOT NULL,
    payload TEXT NOT NULL,
    provenance TEXT NOT NULL,
    status TEXT NOT NULL,
    retry_count INTEGER DEFAULT 0
);

CREATE TABLE IF NOT EXISTS quarantine (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    employee_id TEXT,
    reasons TEXT NOT NULL,
    severity TEXT NOT NULL,
    payload TEXT NOT NULL,
    created_ts TEXT NOT NULL,
    gate_version TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS silver_employees (
    employee_id TEXT PRIMARY KEY,
    track TEXT NOT NULL,
    full_name TEXT NOT NULL,
    as_of_ts TEXT NOT NULL,
    packet_json TEXT NOT NULL,
    content_hash TEXT NOT NULL,
    pii_masked INTEGER DEFAULT 1
);

CREATE TABLE IF NOT EXISTS feature_values (
    employee_id TEXT NOT NULL,
    feature_name TEXT NOT NULL,
    feature_value REAL NOT NULL,
    as_of_ts TEXT NOT NULL,
    feature_def_version TEXT NOT NULL,
    sources TEXT NOT NULL,
    PRIMARY KEY (employee_id, feature_name, as_of_ts, feature_def_version)
);

CREATE TABLE IF NOT EXISTS learning_plans (
    plan_id TEXT PRIMARY KEY,
    employee_id TEXT NOT NULL,
    track TEXT NOT NULL,
    version INTEGER NOT NULL,
    parent_plan_id TEXT,
    created_ts TEXT NOT NULL,
    status TEXT NOT NULL,
    plan_json TEXT NOT NULL,
    dataset_hash TEXT NOT NULL,
    feature_def_version TEXT NOT NULL,
    rule_prompt_version TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS timeline_versions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    plan_id TEXT NOT NULL,
    version INTEGER NOT NULL,
    weekly_hours REAL NOT NULL,
    diff_json TEXT NOT NULL,
    created_ts TEXT NOT NULL,
    event_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS audit_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT NOT NULL,
    stage TEXT NOT NULL,
    employee_id TEXT,
    event TEXT NOT NULL,
    details TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS versions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    entity_type TEXT NOT NULL,
    entity_id TEXT NOT NULL,
    version_hash TEXT NOT NULL,
    created_ts TEXT NOT NULL,
    meta TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS drift_alerts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT NOT NULL,
    signal TEXT NOT NULL,
    severity TEXT NOT NULL,
    details TEXT NOT NULL
);
"""


def connect(path: Path | None = None) -> sqlite3.Connection:
    ensure_output_dirs()
    db_path = path or SQLITE_PATH
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(path: Path | None = None) -> sqlite3.Connection:
    conn = connect(path)
    conn.executescript(SCHEMA)
    conn.commit()
    return conn


def audit(conn: sqlite3.Connection, stage: str, event: str, details: dict | str, employee_id: str | None = None) -> None:
    from src.utils import json_dumps, now_iso

    conn.execute(
        "INSERT INTO audit_log (ts, stage, employee_id, event, details) VALUES (?, ?, ?, ?, ?)",
        (now_iso(), stage, employee_id, event, json_dumps(details) if not isinstance(details, str) else details),
    )


def rows_to_dicts(rows: list[sqlite3.Row]) -> list[dict]:
    return [dict(r) for r in rows]
