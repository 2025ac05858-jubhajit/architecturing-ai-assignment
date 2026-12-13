"""Content-addressed versions for datasets, feature defs, rules, and plans."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from src.settings import CONFIG_DIR, FEATURE_DEF_VERSION, RULE_PROMPT_VERSION, SAMPLE_DIR, VERSIONS_DIR
from src.utils import now_iso, sha256_file, sha256_obj, sha256_text


def dataset_hash(sample_dir: Path | None = None) -> str:
    root = sample_dir or SAMPLE_DIR
    hashes = []
    for path in sorted(root.rglob("*")):
        if path.is_file():
            hashes.append(f"{path.relative_to(root).as_posix()}:{sha256_file(path)}")
    return sha256_text("\n".join(hashes))


def config_hash() -> str:
    hashes = []
    for path in sorted(CONFIG_DIR.rglob("*")):
        if path.is_file():
            hashes.append(f"{path.relative_to(CONFIG_DIR).as_posix()}:{sha256_file(path)}")
    return sha256_text("\n".join(hashes))


def record_version(conn: sqlite3.Connection, entity_type: str, entity_id: str, version_hash: str, meta: dict) -> None:
    conn.execute(
        "INSERT INTO versions (entity_type, entity_id, version_hash, created_ts, meta) VALUES (?, ?, ?, ?, ?)",
        (entity_type, entity_id, version_hash, now_iso(), json.dumps(meta, default=str)),
    )
    conn.commit()
    VERSIONS_DIR.mkdir(parents=True, exist_ok=True)
    (VERSIONS_DIR / f"{entity_type}_{entity_id}.json").write_text(
        json.dumps({"hash": version_hash, "meta": meta, "ts": now_iso()}, indent=2),
        encoding="utf-8",
    )


def snapshot_bundle() -> dict:
    return {
        "dataset_hash": dataset_hash(),
        "config_hash": config_hash(),
        "feature_def_version": FEATURE_DEF_VERSION,
        "rule_prompt_version": RULE_PROMPT_VERSION,
        "created_ts": now_iso(),
    }


def persist_plan(conn: sqlite3.Connection, plan: dict, parent: str | None = None) -> None:
    conn.execute(
        """INSERT OR REPLACE INTO learning_plans
           (plan_id, employee_id, track, version, parent_plan_id, created_ts, status,
            plan_json, dataset_hash, feature_def_version, rule_prompt_version)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            plan["plan_id"],
            plan["employee_id"],
            plan["track"],
            plan["version"],
            parent or plan.get("parent_plan_id"),
            now_iso(),
            plan["status"],
            json.dumps(plan, default=str),
            plan.get("dataset_hash") or "",
            plan.get("feature_def_version") or FEATURE_DEF_VERSION,
            plan.get("rule_prompt_version") or RULE_PROMPT_VERSION,
        ),
    )
    record_version(
        conn,
        "plan",
        plan["plan_id"],
        plan.get("content_hash") or sha256_obj(plan),
        {"employee_id": plan["employee_id"], "version": plan["version"]},
    )


def persist_timeline_diff(conn: sqlite3.Connection, plan: dict, diff: dict, event: dict) -> None:
    conn.execute(
        """INSERT INTO timeline_versions (plan_id, version, weekly_hours, diff_json, created_ts, event_json)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (
            plan["plan_id"],
            plan["version"],
            plan["weekly_available_hours"],
            json.dumps(diff, default=str),
            now_iso(),
            json.dumps(event, default=str),
        ),
    )
    conn.commit()
