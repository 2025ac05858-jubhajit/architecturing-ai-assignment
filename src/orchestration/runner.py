"""End-to-end DAG: ingest → quality → features → plan → schedule listener.

Each stage writes JSONL logs and audit rows. Failures quarantine a record
without aborting the rest of the batch.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from src.features.engine import compute_features, persist_features
from src.ingestion.loader import assemble_packets, ingest_sample_tree, promote_to_silver, quarantine_record
from src.orchestration.drift import scan_drift
from src.planning.engine import generate_plan, load_catalogue, load_rubrics
from src.quality.gates import validate_packet
from src.schedule.engine import apply_capacity_change
from src.settings import DUCKDB_PATH, LOGS_DIR, PLANS_DIR, SAMPLE_DIR, SQLITE_PATH, VECTOR_DIR, ensure_output_dirs
from src.store.db import audit, init_db
from src.store.vector_store import VectorStore, module_text
from src.store.warehouse import refresh_warehouse
from src.utils import dump_json, load_json, now_iso
from src.versioning.lineage import (
    dataset_hash,
    persist_plan,
    persist_timeline_diff,
    record_version,
    snapshot_bundle,
)

# module_text is in vector_store; keep import local if helper missing
def _mod_text(mod: dict) -> str:
    return module_text(mod)


class StageLogger:
    def __init__(self, run_id: str) -> None:
        ensure_output_dirs()
        self.path = LOGS_DIR / f"run_{run_id}.jsonl"
        self.records: list[dict] = []

    def emit(self, stage: str, status: str, **kwargs) -> None:
        rec = {"ts": now_iso(), "stage": stage, "status": status, **kwargs}
        self.records.append(rec)
        with self.path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, default=str) + "\n")


def _index_catalogue(store: VectorStore) -> None:
    for mod in load_catalogue()["modules"]:
        store.add("modules", mod["id"], _mod_text(mod), {"title": mod["title"], "track": mod["track"]})
    for rub in load_rubrics()["rubrics"]:
        store.add("rubrics", rub["id"], rub["title"] + " " + " ".join(rub.get("criteria") or []), rub)


def _reset_runtime_stores() -> None:
    """Each demo run is a clean batch so quarantine/plan counts are deterministic."""
    ensure_output_dirs()
    for path in (SQLITE_PATH, DUCKDB_PATH):
        if path.exists():
            path.unlink()
    collections = VECTOR_DIR / "collections.json"
    if collections.exists():
        collections.unlink()


def run_pipeline(apply_disruption: bool = True) -> dict:
    _reset_runtime_stores()
    run_id = now_iso().replace(":", "").replace("+", "_")
    log = StageLogger(run_id)
    conn = init_db()
    store = VectorStore()
    bundle = snapshot_bundle()
    record_version(conn, "dataset", "synthetic_v1", bundle["dataset_hash"], bundle)
    record_version(conn, "feature_def", bundle["feature_def_version"], bundle["config_hash"], bundle)
    record_version(conn, "rules", bundle["rule_prompt_version"], bundle["config_hash"], bundle)

    log.emit("ingest", "started")
    ingest_result = ingest_sample_tree(conn)
    log.emit("ingest", "success", count=ingest_result["count"], errors=len(ingest_result["errors"]))
    audit(conn, "ingest", "batch_complete", ingest_result)

    packets = assemble_packets()
    gate_results = []
    silver = []
    quarantined = []

    log.emit("quality_gates", "started", packets=len(packets))
    for packet in packets:
        result = validate_packet(packet)
        gate_results.append({k: v for k, v in result.items() if k != "masked_packet"})
        dump_json(PLANS_DIR / f"gate_{packet.get('employee_id')}.json", gate_results[-1])
        if result["status"] == "pass":
            promote_to_silver(conn, packet, result)
            silver.append(packet)
            log.emit("quality_gates", "pass", employee_id=packet.get("employee_id"))
        else:
            quarantine_record(conn, packet, result)
            quarantined.append(result)
            log.emit("quality_gates", "quarantine", employee_id=packet.get("employee_id"), errors=result["error_count"])
    log.emit("quality_gates", "success", passed=len(silver), quarantined=len(quarantined))

    # Vector index: JDs + adhoc of silver only (quarantine must not pollute retrieval)
    for packet in silver:
        jd = packet.get("jd") or {}
        if jd:
            store.add("jds", jd.get("jd_id") or packet["employee_id"], jd.get("text") or "", jd)
        for doc in packet.get("documents") or []:
            store.add("adhoc_docs", doc.get("title") or "doc", doc.get("text") or "", {"employee_id": packet.get("employee_id")})
    _index_catalogue(store)
    store.fit()
    store.persist()

    log.emit("feature_store", "started")
    feature_rows = []
    for packet in silver:
        row = compute_features(packet, vector_store=store)
        persist_features(conn, row)
        feature_rows.append(row)
        log.emit("feature_store", "success", employee_id=row["employee_id"], n_features=len(row["features"]))
    log.emit("feature_store", "success", employees=len(feature_rows))

    log.emit("plan_eval", "started")
    plans = []
    feat_by_emp = {r["employee_id"]: r for r in feature_rows}
    for packet in silver:
        row = feat_by_emp[packet["employee_id"]]
        plan = generate_plan(packet, row, store)
        persist_features(conn, row)
        dump_json(PLANS_DIR / f"features_{row['employee_id']}.json", row)
        persist_plan(conn, plan)
        dump_json(PLANS_DIR / f"{plan['plan_id']}.json", plan)
        plans.append(plan)
        log.emit("plan_eval", "success", employee_id=plan["employee_id"], plan_id=plan["plan_id"], weeks=plan["span_weeks"])
    log.emit("plan_eval", "success", plans=len(plans))

    diffs = []
    if apply_disruption:
        log.emit("schedule_listen", "started")
        event_path = SAMPLE_DIR / "schedule_events" / "disruption_release_crunch.json"
        event = load_json(event_path)
        new_hours = float(event["payload"]["weekly_available_hours"])
        updated = []
        for plan in plans:
            if plan["employee_id"] not in event["applies_to"]:
                updated.append(plan)
                continue
            new_plan, diff = apply_capacity_change(plan, new_hours, event)
            persist_plan(conn, new_plan, parent=plan["plan_id"])
            persist_timeline_diff(conn, new_plan, diff, event)
            dump_json(PLANS_DIR / f"{new_plan['plan_id']}.json", new_plan)
            dump_json(PLANS_DIR / f"diff_{plan['employee_id']}.json", diff)
            diffs.append(diff)
            updated.append(new_plan)
            log.emit(
                "schedule_listen",
                "success",
                employee_id=plan["employee_id"],
                from_weeks=diff["from_span_weeks"],
                to_weeks=diff["to_span_weeks"],
            )
        plans = updated
        log.emit("schedule_listen", "success", diffs=len(diffs))
    else:
        log.emit("schedule_listen", "skipped")

    alerts = scan_drift(conn, silver, plans)
    log.emit("drift", "success", alerts=len(alerts))
    warehouse = refresh_warehouse()
    log.emit("warehouse", "success", **warehouse)

    summary = {
        "run_id": run_id,
        "log_path": str(log.path),
        "dataset_hash": dataset_hash(),
        "ingest": ingest_result,
        "gates": gate_results,
        "silver_employees": [p["employee_id"] for p in silver],
        "quarantined": [q["employee_id"] for q in quarantined],
        "features": feature_rows,
        "plans": plans,
        "diffs": diffs,
        "drift_alerts": alerts,
        "warehouse": warehouse,
        "versions": bundle,
    }
    dump_json(PLANS_DIR / "last_run_summary.json", {k: v for k, v in summary.items() if k not in {"plans", "features"}})
    conn.close()
    return summary


def main() -> None:
    summary = run_pipeline(apply_disruption=True)
    print(json.dumps({
        "run_id": summary["run_id"],
        "silver": summary["silver_employees"],
        "quarantined": summary["quarantined"],
        "plans": [p["plan_id"] for p in summary["plans"]],
        "log": summary["log_path"],
    }, indent=2))


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    main()
