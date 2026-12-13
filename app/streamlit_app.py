"""L&D Competency Pipeline — evaluator demo.

Run from the project root:
    streamlit run app/streamlit_app.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import pandas as pd
import streamlit as st

from src.governance.rbac import DISCLAIMER, filter_packet, rbac_config
from src.ingestion.loader import assemble_packets
from src.orchestration.runner import run_pipeline
from src.settings import FEATURE_DEF_VERSION, PIPELINE_VERSION, RULE_PROMPT_VERSION
from src.store.db import connect, init_db, rows_to_dicts

st.set_page_config(
    page_title="L&D Competency Pipeline",
    page_icon="◆",
    layout="wide",
)

PAGES = [
    "Overview",
    "Run pipeline",
    "Quality gates",
    "Feature store",
    "Learning plans",
    "Schedule recalc",
    "Versioning & audit",
    "Governance / RBAC",
]


def _load_summary():
    return st.session_state.get("summary")


def _ensure_db():
    init_db()


def _query(sql: str, params: tuple = ()) -> list[dict]:
    _ensure_db()
    conn = connect()
    try:
        cur = conn.execute(sql, params)
        return rows_to_dicts(cur.fetchall())
    except Exception:
        return []
    finally:
        conn.close()


def sidebar():
    st.sidebar.title("L&D AI Platform")
    st.sidebar.caption(PIPELINE_VERSION)
    page = st.sidebar.radio("Stage", PAGES, index=0)
    role = st.sidebar.selectbox("Acting as role", ["ld_partner", "manager", "employee", "sme_assessor"])
    st.sidebar.info(DISCLAIMER)
    return page, role


def page_overview():
    st.title("End-to-end L&D data & feature pipeline")
    st.write(
        "Prototype for **Competency Development, Onboarding & Career Progression**. "
        "AI recommends and drafts; humans review and approve. Promotions and probation are never auto-decided."
    )
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Tracks", "3")
    c2.metric("Synthetic cases", "4")
    c3.metric("Storage layers", "5")
    c4.metric("Run modes", "Batch / on-demand / event")
    st.subheader("Employee journeys")
    st.markdown(
        """
        | Case | Employee | Track | What the system uses |
        |---|---|---|---|
        | 1 | Priya Sharma (EMP-1001) | New-hire onboarding | Resume, interview, JD, Week-1 unsaid notes, KT, transcript |
        | 2 | Rahul Mehta (EMP-2047) | Internal promotion | Current vs target JD, appraisals, 360, project history |
        | 3 | Aisha Khan (EMP-3112) | Work-stack / PoC shift | Current stack, PoC brief, KT, tight demo window |
        | 4 | Vikram Rao (EMP-4000) | Malformed (gate proof) | Missing JD version, PII, conflicting feedback, contradictory leave |
        """
    )
    st.subheader("Architecture (logical)")
    st.markdown(
        """
        **Sources** → **Bronze (raw + hash + provenance)** → **Quality gates**
        → pass: **Silver** / fail: **Quarantine**
        → **Feature store** (same function offline & online)
        → **Plan + rubric engine** → **OLTP active plans**
        → **Event listener** recalculates timelines (versioned diff)
        → **DuckDB OLAP** for quality and capacity metrics
        → **Vector/document store** for JDs, modules, rubrics, KT docs
        """
    )
    st.subheader("Human–AI posture")
    st.success("AI drafts plans and evaluation rubrics. Manager / L&D / SME sign off. Must-not-do: auto-approve promotion, auto-fail probation, treat approved leave as low engagement, leak future outcomes into features.")


def page_run():
    st.title("Orchestrated run")
    st.write("DAG: ingest → quality gates → feature store → plan & evaluation → schedule listener → drift scan → warehouse.")
    apply_event = st.checkbox("Apply release-crunch schedule event (6h/week → 1.5h/week)", value=True)
    if st.button("Run end-to-end pipeline", type="primary"):
        with st.spinner("Running governed pipeline…"):
            summary = run_pipeline(apply_disruption=apply_event)
        st.session_state["summary"] = summary
        st.success(f"Run complete: {summary['run_id']}")
    summary = _load_summary()
    if not summary:
        st.info("Run the pipeline to populate Silver, the feature store, plans, and logs. You can also run `python run_pipeline.py`.")
        return
    a, b, c, d = st.columns(4)
    a.metric("Bronze objects", summary["warehouse"].get("bronze_objects", "—"))
    b.metric("Silver employees", len(summary["silver_employees"]))
    c.metric("Quarantined", len(summary["quarantined"]))
    d.metric("Plans (incl. versions)", summary["warehouse"].get("plans", "—"))
    st.subheader("Stage log (tail)")
    log_path = Path(summary["log_path"])
    if log_path.exists():
        lines = log_path.read_text(encoding="utf-8").strip().splitlines()
        rows = [json.loads(x) for x in lines[-18:]]
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
    st.caption(f"Full JSONL log: `{summary['log_path']}`")


def page_gates(role: str):
    st.title("Data quality gates & quarantine")
    st.write("Schema, consent, JD/rubric freshness, feedback conflicts, missing schedule, contradictory capacity, and DPDP PII checks run **before** feature engineering.")
    summary = _load_summary()
    gates = summary["gates"] if summary else []
    if not gates:
        rows = _query("SELECT employee_id, reasons, created_ts, gate_version FROM quarantine")
        if not rows:
            st.warning("No gate results yet. Run the pipeline.")
            return
        st.subheader("Quarantine table")
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
        return
    cols = st.columns(len(gates))
    for col, g in zip(cols, gates):
        label = "PASS" if g["status"] == "pass" else "QUARANTINE"
        col.metric(g.get("employee_id") or "unknown", label, delta=f"{g['error_count']} errors", delta_inverse=True)
    st.subheader("Gate detail")
    emp = st.selectbox("Record", [g["employee_id"] for g in gates])
    chosen = next(g for g in gates if g["employee_id"] == emp)
    st.json({k: chosen[k] for k in chosen if k != "masked_packet"})
    if chosen["status"] == "quarantine":
        st.error("This record did **not** enter Silver, the feature store, or plan generation. Fallback: skip plan, keep audit.")
    else:
        st.success("Promoted to Silver with PII-masked payload and provenance hash.")
    if role != "ld_partner":
        st.info("Full quarantine payloads are restricted to the L&D partner role (RBAC).")


def page_features():
    st.title("Unified feature store")
    st.write(
        f"Offline batch and on-demand serving call the same `compute_features(packet, as_of_ts)` "
        f"(def version **{FEATURE_DEF_VERSION}**). Future outcomes are stripped. Leave changes capacity, not fitment."
    )
    rows = _query(
        "SELECT employee_id, feature_name, feature_value, as_of_ts, feature_def_version FROM feature_values ORDER BY employee_id, feature_name"
    )
    if not rows:
        st.warning("Run the pipeline first.")
        return
    df = pd.DataFrame(rows)
    emp = st.selectbox("Employee", sorted(df["employee_id"].unique()))
    pivot = df[df["employee_id"] == emp].pivot_table(index="feature_name", values="feature_value", aggfunc="first")
    st.dataframe(pivot, use_container_width=True)
    st.subheader("Safeguards")
    st.markdown(
        """
        - **Skew:** one transformation module, catalogue-fitted vectorizer, pinned feature-def version.
        - **Leakage:** `promotion_outcome`, `poc_success`, `probation_result`, `post_training_score`, `committee_decision` dropped; `event_ts <= as_of_ts`.
        - **Fairness:** rotational shifts / approved leave scale `weekly_available_learning_hours` only.
        """
    )


def _plans_from_db() -> list[dict]:
    rows = _query("SELECT plan_id, employee_id, track, version, status, plan_json FROM learning_plans ORDER BY employee_id, version")
    out = []
    for r in rows:
        plan = json.loads(r["plan_json"])
        plan["_row"] = r
        out.append(plan)
    return out


def page_plans():
    st.title("Customised plans & evaluation criteria")
    plans = _plans_from_db()
    if not plans:
        st.warning("Run the pipeline first.")
        return
    latest = {}
    for p in plans:
        key = p["employee_id"]
        if key not in latest or p["version"] >= latest[key]["version"]:
            latest[key] = p
    # Prefer v1 for this page if user wants original; show selector
    emp = st.selectbox("Employee", list(latest.keys()))
    versions = [p for p in plans if p["employee_id"] == emp]
    ver = st.selectbox("Plan version", [p["plan_id"] for p in versions], index=len(versions) - 1)
    plan = next(p for p in versions if p["plan_id"] == ver)
    st.caption(plan.get("disclaimer"))
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Track", plan["track"])
    m2.metric("Hours / week", plan["weekly_available_hours"])
    m3.metric("Total hours", plan["total_hours"])
    m4.metric("Span (weeks)", plan["span_weeks"])
    st.write(plan.get("narrative"))
    table = []
    for item in plan["items"]:
        ev = item["evaluation"]
        table.append(
            {
                "Module": item["title"],
                "Weeks": f"{item['start_week']}–{item['end_week']}",
                "Hours": item["duration_hours"],
                "Prereqs": ", ".join(item["prerequisites"]) or "—",
                "Eval task": ev["task"],
                "Rubric": ev["rubric_id"],
                "Pass ≥": ev["pass_threshold"],
                "Reviewer": ev["reviewer_role"],
                "Sign-off": ev["sign_off"],
            }
        )
    st.dataframe(pd.DataFrame(table), use_container_width=True, hide_index=True)
    st.caption(f"Rules {RULE_PROMPT_VERSION} · catalogue {plan.get('catalogue_version')} · narrative backend: {plan.get('narrative_backend')}")


def page_schedule():
    st.title("Event-driven timeline recalculation")
    st.write("A work-schedule change (release crunch: **6h → 1.5h / week**) shifts module windows and evaluation checkpoints without breaking prerequisite order. Diffs are versioned.")
    diffs = _query("SELECT plan_id, version, weekly_hours, diff_json, created_ts FROM timeline_versions ORDER BY id")
    if not diffs:
        st.warning("Run the pipeline with the schedule event enabled.")
        return
    labels = [f"{d['plan_id']} (v{d['version']}, {d['weekly_hours']} h/w)" for d in diffs]
    idx = st.selectbox("Timeline version", range(len(labels)), format_func=lambda i: labels[i])
    diff = json.loads(diffs[idx]["diff_json"])
    k1, k2, k3 = st.columns(3)
    k1.metric("Hours / week", f"{diff['from_hours']} → {diff['to_hours']}")
    k2.metric("Span (weeks)", f"{diff['from_span_weeks']} → {diff['to_span_weeks']}")
    k3.metric("Prereqs preserved", "Yes" if diff.get("prerequisites_preserved") else "No")
    rows = []
    for m in diff.get("modules") or []:
        rows.append(
            {
                "Module": m["title"],
                "Before": f"W{m['from']['start_week']}–W{m['from']['end_week']}",
                "After": f"W{m['to']['start_week']}–W{m['to']['end_week']}",
            }
        )
    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
    st.json(diff.get("event"))


def page_versions():
    st.title("Versioning, lineage & drift")
    vers = _query("SELECT entity_type, entity_id, version_hash, created_ts, meta FROM versions ORDER BY id DESC LIMIT 40")
    if vers:
        st.subheader("Version registry")
        pretty = []
        for v in vers:
            pretty.append({**{k: v[k] for k in v if k != "meta"}, "meta": v["meta"][:120]})
        st.dataframe(pd.DataFrame(pretty), use_container_width=True, hide_index=True)
    audit_rows = _query("SELECT ts, stage, employee_id, event FROM audit_log ORDER BY id DESC LIMIT 30")
    st.subheader("Audit log")
    if audit_rows:
        st.dataframe(pd.DataFrame(audit_rows), use_container_width=True, hide_index=True)
    alerts = _query("SELECT ts, signal, severity, details FROM drift_alerts ORDER BY id DESC")
    st.subheader("Drift monitors (review triggers only)")
    if alerts:
        st.dataframe(pd.DataFrame(alerts), use_container_width=True, hide_index=True)
    st.info("Continual-learning policy: alerts open an L&D review queue. Promotion bars and rubric versions are never silently updated.")


def page_rbac(role: str):
    st.title("Governance, DPDP & RBAC")
    cfg = rbac_config()
    st.write(f"**Purpose limitation:** {cfg['purpose_limitation']}")
    st.write(f"Viewing as **{role}**.")
    packets = assemble_packets()
    names = [f"{p.get('employee_id')} ({p.get('track')})" for p in packets]
    choice = st.selectbox("Packet", names)
    packet = packets[names.index(choice)]
    view = filter_packet(packet, role)
    st.json(
        {
            "employee": view.get("employee"),
            "has_interview": "interview_feedback" in view,
            "has_360": "feedback_360" in view,
            "has_schedule": "schedule" in view,
            "jd_id": (view.get("jd") or {}).get("jd_id"),
        }
    )
    st.subheader("Must-not-do boundaries")
    st.markdown("\n".join(f"- `{x}`" for x in cfg["must_not_do"]))
    with st.expander("Role permissions"):
        st.json(cfg["roles"])


def main():
    page, role = sidebar()
    if page == "Overview":
        page_overview()
    elif page == "Run pipeline":
        page_run()
    elif page == "Quality gates":
        page_gates(role)
    elif page == "Feature store":
        page_features()
    elif page == "Learning plans":
        page_plans()
    elif page == "Schedule recalc":
        page_schedule()
    elif page == "Versioning & audit":
        page_versions()
    else:
        page_rbac(role)


main()
