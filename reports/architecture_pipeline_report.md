# Architecture & Pipeline Report

**Architecting AI Systems – Assignment I**  
**Title:** End-to-End Data & Feature Pipeline for an AI-Enabled L&D Competency, Onboarding & Career Progression System

| Field | Value |
|---|---|
| Group Number | 86 |
| Member 1 | Jubhajit Deb, ID 2025ac05858 |
| Member 2 | Jyoti Maurya, ID 2025ac05813 |
| Member 3 | Jonishvivington.S, ID 2025ac05196 |
| Member 4 | Kondepudi Reethu, ID 2025ac05754 |
| Demo walkthrough video | https://drive.google.com/file/d/1niSnU2cM0e4zO6KJEX-httmtV8M0bvYb/view?usp=drive_link |
| GitHub repository | https://github.com/2025ac05858-jubhajit/architecturing-ai-assignment |

**Demo video (max 5 minutes):** https://drive.google.com/file/d/1niSnU2cM0e4zO6KJEX-httmtV8M0bvYb/view?usp=drive_link

**GitHub repository:** https://github.com/2025ac05858-jubhajit/architecturing-ai-assignment

Share the Drive video and this GitHub repo with all professors and learning facilitators for the subject.

---

## 1. Concept of Operations (CONOPS) & problem framing

### 1.1 Problem

Enterprise L&D catalogues are static. They do not match day-to-day work: undocumented team rituals during onboarding, promotion bars that are social as well as technical, or a three-week PoC that suddenly demands a new cloud stack. This system produces **draft** personalised learning plans, **objective** post-training evaluation criteria, and **versioned** timelines that move when work schedules move — without leaking future outcomes or punishing people for approved leave.

### 1.2 System boundary

**In scope:** multi-source ingestion; quality gates; Bronze / Silver / OLAP / vector / OLTP storage; a unified feature store; plan and rubric generation for three tracks; event-driven timeline recalculation; versioning, audit, drift *triggers*.

**Out of scope (must-not-do):** auto-approving promotions; auto-failing probation; using the plan score as the sole employment decision; joining promotion-committee raw notes or post-training scores into features; exposing Aadhaar / PAN / raw calendars; silent auto-update of promotion bars.

### 1.3 Personas and human–AI posture

| Persona | Goal | AI does | Human does |
|---|---|---|---|
| Employee | Understand the draft plan and evaluation tasks | Drafts ordered modules and dates | Requests changes; completes tasks |
| Reporting / hiring / PoC manager | Confirm that the plan fits delivery reality | Flags high-load windows; proposes reviewers | Approves plan; signs off practical tasks |
| L&D partner | Catalogue quality, fairness, audit | Runs batch sweeps; quarantine dashboards; drift alerts | Approves catalogue versions; never delegates promotion |
| SME assessor | Score a specific rubric | Attaches task, threshold, rubric ID | Scores 1–5; pass/fail of the *module*, not of employment |

**Posture:** AI recommends and drafts; humans review and approve. Every generated plan is `draft_pending_human_review` with `sign_off: pending_human`.

### 1.4 Three journeys

1. **New-hire onboarding (Priya Sharma, EMP-1001).** Resume + interview positives/gaps + official JD + Week-1 *unsaid* notes (Jenkins `pay-ci`, stale on-call wiki, `payctl`, Treasury Slack handshake). Batch mode can pre-stage a plan before joining; on-demand regenerates after the Week-1 check-in.
2. **Internal promotion (Rahul Mehta, EMP-2047).** Current vs target JD, two appraisal cycles, anonymised 360, delivery history. On-demand at nomination. Committee decision is a **holdout** and is not a feature.
3. **Work-stack / assignment / PoC shift (Aisha Khan, EMP-3112).** Current React stack vs AWS Lambda + Bedrock PoC brief, 24 Dec 2025 demo. On-demand when the employee is tagged to the PoC. PoC commercial success is a **holdout**.

### 1.5 Run modes

| Mode | Trigger | Example |
|---|---|---|
| Batch | Nightly / pre-joining / promotion sweep | Ingest HR exports; rebuild Silver and warehouse KPIs |
| On-demand / online | Week-1 check-in, nomination, PoC tag | `compute_features(packet, as_of_ts)` then `generate_plan` |
| Event-driven | Leave, release crunch, PoC deadline shift | `apply_capacity_change` writes plan vN+1 and a timeline diff |

Training-serving consistency: batch and on-demand call **the same** Python function. Event-driven recalculation **does not recompute fitment**; it only re-packs dates given new capacity so a crunch cannot be misread as a skill regression.

### 1.6 Operational constraints

- India DPDP: purpose limitation (learning-plan drafting only), data minimisation, role-based access, consent flag required to enter Silver.
- Enterprise HR: interview notes and 360 identities are not employee-visible; committee notes are not in the serving path.
- Latency NFR for schedule updates: target **< 5 seconds** on-box for a single event (prototype is in-process; no message bus required for the assignment demo).
- Availability: fully offline. LLM narrative rewrite is optional.

### 1.7 Success metrics

**Business**

- Plan relevance: share of recommended modules whose skills intersect the employee’s gap set (prototype logs `gap_skills` vs module skills).
- Manager acceptance rate of drafts (human KPI; workflow status is `draft_pending_human_review` until sign-off).
- Time-to-first-plan after Week-1 or PoC tag (on-demand path).

**ML / AI**

- Retrieval hit quality: cosine / TF-IDF overlap of selected modules vs gap query.
- Rubric coverage: every plan item has `rubric_id`, threshold, reviewer role, practical task.
- Leakage tests: outcome fields stripped; point-in-time `event_ts <= as_of_ts`.
- Fairness parity: fitment features identical if only leave/shift changes; capacity features may change.

**NFR**

- Schedule-update latency (event → versioned diff).
- Auditability: Bronze hash, gate version, feature-def version, rule version, plan content hash.
- Quality: quarantine rate on malformed feeds; Case 4 must never reach Silver.

Skill lift after training is a **post-hoc** business KPI. It uses evaluation scores that are **forbidden** as training features — continual learning may *review* lift, not train on the same labels in the serving path.

---

## 2. Data ingestion & multi-layer storage

### 2.0 End-to-end architecture

Figure 1 is the logical architecture used in the prototype: four source classes land in Bronze, quality gates split Silver from quarantine, and only gate-passed records reach the five serving layers (OLAP, vector/document, feature store, OLTP). Plan generation and timeline recalculation emit **drafts**; personas review and approve. Batch, on-demand, and event-driven modes share the same feature function so a schedule crunch cannot be mistaken for a skill regression.

![Figure 1. Logical system architecture](figures/system_architecture.png)

*Figure 1. Logical architecture of the L&D competency pipeline. AI recommends; humans approve.*

```mermaid
flowchart TB
  subgraph sources [MultiSourceInputs]
    Profiles[EmployeeRoleProfiles]
    Catalogue[LearningRubricCatalogue]
    Schedule[ScheduleWorkloadSignals]
    Adhoc[AdhocDocsKTNotes]
  end
  subgraph ingest [IngestionAndGates]
    Bronze[BronzeRaw]
    Gates[QualityGates]
    Quarantine[Quarantine]
    Silver[SilverCleansed]
  end
  subgraph stores [MultiLayerStorage]
    OLAP[DuckDB_OLAP]
    Vector[VectorDocumentStore]
    Feat[FeatureStore]
    OLTP[SQLite_OLTP_Plans]
  end
  subgraph engines [DecisionLayer]
    Plan[PlanAndRubricEngine]
    Timeline[ScheduleRecalcEngine]
    HITL[HumanReviewAndApprove]
  end
  sources --> Bronze --> Gates
  Gates -->|fail| Quarantine
  Gates -->|pass| Silver
  Silver --> OLAP
  Silver --> Vector
  Silver --> Feat
  Feat --> Plan --> HITL
  Timeline --> HITL
  Schedule --> Timeline
  Plan --> OLTP
  Timeline --> OLTP
```

Figure 2 is the orchestrated DAG. On-demand serving joins at the feature store; work-schedule events join at the schedule listener. A quarantined Case 4 record does not abort Cases 1-3.

![Figure 2. Orchestrated pipeline DAG](figures/pipeline_dag.png)

*Figure 2. Ingest to warehouse DAG with on-demand and event-driven join points.*

### 2.1 Source map

**Structured**

- Employee master (HRMS-like JSON)
- Job descriptions + versions
- Competency matrix, learning catalogue, rubrics
- HRMS leave / shift / weekly available hours
- Sprint, release, PoC milestone events

**Unstructured / semi-structured**

- Resumes (JSON text in the prototype; PDF parsers can be swapped)
- Interview feedback
- Week-1 unsaid expectation notes
- Appraisals and 360 notes
- PoC briefs, KT documents, meeting transcripts

### 2.2 Storage layout

| Layer | Store | Contents |
|---|---|---|
| Bronze (raw) | Files under `outputs/bronze` + SQLite `bronze_objects` | Exact payload, `content_hash`, `source_uri`, ingest timestamp, retry count |
| Silver (cleansed) | SQLite `silver_employees` | Gate-passed, PII-masked packet JSON |
| Quarantine | SQLite `quarantine` | Failed records + machine-readable reasons |
| OLAP | DuckDB `ld_warehouse.duckdb` | `fact_quality`, `fact_capacity`, plan counts |
| Vector / document | `outputs/vector/collections.json` | Collections: `jds`, `modules`, `rubrics`, `adhoc_docs` |
| OLTP | SQLite `learning_plans`, `timeline_versions` | Active drafts, versions, evaluation checkpoints |

This matches the assignment requirement to separate raw, cleansed, analytical warehouse, vector/document, and low-latency operational stores without standing up cloud warehouses.

### 2.3 Ingestion flow

1. Walk `data/sample/case*` and catalogue-adjacent files.
2. Parse JSON or Markdown. On I/O or decode failure, **retry once**, then mark `bronze_failed` (poison pill — no infinite retry).
3. Persist Bronze with provenance.
4. Assemble a per-employee **packet**.
5. Unstructured docs: section/front-matter parse + shared skill extractor.
6. Reconcile unsaid/PoC skills against the formal JD (`unsaid_only` vs `overlap`). Store the delta with source provenance on the packet.
7. Quality gates (next section).
8. Pass → Silver + vector index. Fail → quarantine, skip features/plans, write audit.

### 2.4 Unstructured reconciliation (Week-1 and PoC)

Week-1 notes for EMP-1001 surface `payctl`, `jenkins`, `treasury-ops` — none of which appear as first-class JD skills. The reconciler records them as `unsaid_only`. Those skills then drive module selection (internal CLI, Jenkins, on-call wiki repair) so the plan matches *actual* week-one work, not only the published JD.

PoC briefs for EMP-3112 list `aws-lambda`, `bedrock`, `guardrails` against a React current stack. Reconciliation becomes the work-stack delta, with ramp urgency from days-to-demo.

---

## 3. Data profiling, quality gates & privacy

### 3.1 Automated checks

| Check | Error condition | Case 4 evidence |
|---|---|---|
| Schema / mandatory | Missing `employee_id`, `track`, `as_of_ts`, JD fields | Missing `jd_version`, `published_ts` |
| Consent | `consent_learning_data` is false | Set false |
| JD freshness | Age > 365 days or version without publish date | Cannot prove freshness |
| Rubric freshness | Declared version ≠ 2025.4 | `2022.1` |
| Feedback conflict | Positive and “not ready” cues in the same cycle | Both present |
| Missing schedule | No feed / no weekly hours | Events empty (plus other fails) |
| Contradictory capacity | Leave consumes the week but hours still high | 8h leave vs 8h claimed |
| PII | Aadhaar, PAN, phone in payload | All three present |

**Pass vs quarantine:** any `error` isolates the record. It is not promoted to Silver and cannot corrupt plans or warehouse skill-lift metrics. Fallback is skip-plan + audit, not a guessed JD.

### 3.2 DPDP and HR governance

Aligned with the Digital Personal Data Protection Act, 2023:

- **Purpose limitation:** config states learning-plan drafting only.
- **Consent:** required to leave Bronze for Silver.
- **Minimisation:** national IDs do not belong on L&D serving records; detection quarantines.
- **Masking:** email/phone/PAN/Aadhaar patterns replaced before Silver persistence.
- **RBAC:** employee / manager / L&D partner / SME views in the demo. Interview raw notes hidden from employees and SMEs; committee raw is never ingested; calendar detail stripped for L&D.
- **Storage:** SQLite file is a stand-in for an access-controlled HR zone; production would add encryption at rest and row-level security.

### 3.3 Profiling (synthetic)

Valid cases have complete masters, dated JDs inside the freshness window, and schedule feeds. Case 4 is the negative control. Gate version `qg-v1.1.0` is stored on each quarantine row for reproducibility.

---

## 4. Feature engineering & unified feature store

### 4.1 Design

One module: `src.features.engine.compute_features`. The feature store is SQLite `feature_values` keyed by `(employee_id, feature_name, as_of_ts, feature_def_version)` plus YAML metadata in `configs/feature_registry.yaml`. This is an assignment-scale **offline = online** store: batch DAG and Streamlit on-demand both call the same function with an `as_of_ts`.

Vector similarity uses a TF-IDF vectorizer **fitted on the catalogue corpus**, not refit per request — the analogue of pinning an embedding model.

### 4.2 Feature metadata

| Name | Group | Formula (short) | Skew / leakage / fairness |
|---|---|---|---|
| resume_jd_jaccard | fitment | Jaccard of normalised skills | Shared normaliser; resume+JD only |
| resume_jd_overlap_score | fitment | Cosine TF-IDF | Shared vectorizer; no outcome text |
| interview_strength_score | fitment | Count + lexicon | `interview_ts <= as_of` |
| interview_gap_severity | fitment | Count + lexicon | Same PIT rule |
| week1_unsaid_delta | fitment | Unsaid skills not in JD / union | Informal work is *scope*, not character |
| promotion_readiness_gap | fitment | Mean positive gap vs TL matrix | Excludes `promotion_outcome`, committee |
| appraisal_strength_avg | fitment | Mean numeric rating | `cycle_end <= as_of` |
| stack_delta_count | fitment | Target stack minus current | Excludes `poc_success` |
| stack_ramp_urgency | fitment | Delta / days-to-deadline | Deadline is an input, not an outcome |
| weekly_available_learning_hours | capacity | Base − leave − high-load | **Leave does not change fitment** |
| upcoming_high_load_flag | capacity | Release/audit/travel/demo in window | Context, not a person penalty |
| leave_adjusted_capacity | capacity | Hours / 6.0 nominal | Scale duration, not gap scores |
| days_to_deadline | capacity | Calendar math | Declared deadline |
| prerequisite_depth | capacity | Longest path after selection | Catalogue version pinned |

### 4.3 Skew, leakage, bias

**Training-serving skew.** No separate “training transformer.” Feature-def version is persisted on every row. Catalogue hash is versioned.

**Leakage.** `LEAKAGE_EXCLUDED_FIELDS` are dropped inside `compute_features`. Synthetic packets even include `leakage_holdout` blocks stating UNKNOWN-at-as-of for promotion and PoC success. Appraisals after `as_of_ts` are ignored.

**Fairness.** Rotational shifts apply a capacity multiplier only. Approved leave reduces hours. `promotion_readiness_gap` and overlap scores do not ingest leave. The plan engine then *lengthens* the calendar instead of marking the employee as low-engagement.

---

## 5. Plan, evaluation criteria & dynamic schedule engine

### 5.1 Generation logic (hybrid, offline-default)

1. Retrieve candidate modules from the vector collection using gap skills + track.
2. Score coverage of gaps + retrieval boost; always include the DPDP awareness module.
3. Pull missing prerequisites; topological sort.
4. Pack modules into weeks using `weekly_available_learning_hours`.
5. Attach evaluation: hands-on task or PoC demo, rubric id/criteria, numeric pass threshold, designated reviewer role, `pending_human` sign-off.
6. Optional LLM rewrite of the **narrative paragraph only** if `LLM_PROVIDER` and a key are set. Scores, order, dates, thresholds, and approvals never come from the LLM. Default backend: `template_offline`.

### 5.2 Sample outputs from the prototype run

JSON artefacts: `outputs/plans/` (regenerate with `python run_pipeline.py`). Measured results:

**Case 1 - Priya Sharma (onboarding)**  
Fitment: resume-JD Jaccard 0.21, overlap 0.23, interview strength 1.0, gap severity 1.0, Week-1 unsaid delta 0.50. Capacity 6.0 h/week. Prerequisite depth 2.  
Draft plan (27 h, 5 weeks) - each item has a practical task, rubric, pass threshold, and human reviewer:

| Order | Module | Weeks | Reviewer |
|---|---|---|---|
| 1 | Production Debugging & Observability | 1-1 | SME |
| 2 | Jenkins Groovy Pipelines (undocumented pay-ci) | 2-2 | Manager |
| 3 | DPDP data-handling | 2-2 | L&D |
| 4 | Kafka payments events | 3-4 | SME |
| 5 | On-call wiki repair | 4-4 | SME |
| 6 | Internal CLI payctl & Treasury handshake | 5-5 | Manager |

After the 1.5 h/week crunch the span becomes **5 -> 18 weeks**. Prerequisites still hold (debug before Kafka; Jenkins before payctl).

**Case 2 - Rahul Mehta (promotion)**  
promotion_readiness_gap 0.68, appraisal average 3.5, high-load flag 1 (year-end release). Committee decision is not in the feature vector.  
Draft plan (30 h, 7 weeks at 4.475 h/week): DPDP, stakeholder management, system design, mentoring, delivery ownership, **evidence portfolio reviewed by L&D for completeness only**. After crunch: **7 -> 20 weeks**.

**Case 3 - Aisha Khan (PoC shift)**  
stack_delta_count 9, ramp urgency 1.0, days_to_deadline 20, high-load (poc_demo) 1. PoC success is held out.  
Draft plan (21 h, 4 weeks): DPDP, Lambda, Bedrock guardrails, React integration, demo/KT. After crunch: **4 -> 14 weeks** - the engine lengthens the calendar rather than dropping the 24 Dec evaluation, leaving a human to re-scope.

**Case 4 - Vikram Rao**  
Quarantined (6 errors): consent false, missing JD version, stale rubric 2022.1, contradictory leave vs hours, interview conflict, Aadhaar/PAN/phone. Zero plans generated.

### 5.3 Event-driven recalc

Event `two_week_release_crunch` sets capacity to **1.5 h/week** for all three valid employees. `apply_capacity_change`:

- keeps module **order** (prerequisites already topo-sorted);
- re-packs hours into later weeks;
- writes `PLAN-…-v2`, parent pointer, and `timeline_versions.diff_json`;
- does not alter fitment features.

This is the required before/after demonstration for a release crunch, leave, or PoC deadline pressure.

---

## 6. Versioning, observability & orchestration

### 6.1 DAG

`ingest → quality_gates → feature_store → plan_eval → schedule_listen → drift → warehouse`

Stage logger: `outputs/logs/run_*.jsonl`. SQLite `audit_log` mirrors stage events. A single Case 4 failure does not abort Priya/Rahul/Aisha.

### 6.2 Versions

- Dataset hash over all sample files
- Config / catalogue hash
- Feature-def version string
- Rule/prompt version string
- Plan `content_hash` and integer `version` with `parent_plan_id`

Rollback = serve the previous `plan_id`.

### 6.3 Drift and continual learning

Detectors (review **triggers**, not auto-writers):

- New stack tokens in PoC briefs vs known lexicon
- Promotion-bar keyword drift vs expected TL terms
- Timeline span exploding after repeated crunches
- Catalogue/rubric pin informational alert

Policy: L&D must approve a new `catalogue-20xx.x`. The system must not silently raise the promotion bar.

### 6.4 Monitoring (prototype)

Warehouse facts: bronze count, silver count, quarantine count, plans. Streamlit surfaces logs, diffs, and drift rows for the live demo.

---

## 7. Tool justification and trade-offs

| Choice | Why | Trade-off |
|---|---|---|
| Python 3 | Common for data/ML courses; easy to read | Not a JVM enterprise bus |
| Streamlit | Fast, honest demo of gates, three plans, live recalc | Not a production portal |
| SQLite | Zero-ops OLTP + Bronze/Silver on a laptop | Replace with Postgres + IAM in production |
| DuckDB | Real OLAP SQL without Snowflake | File-based; not a shared warehouse |
| TF-IDF vector store | Offline, no 80 MB model download, same API as a vector DB | Weaker semantics than MiniLM; documented swap path to Chroma + sentence-transformers |
| YAML catalogues | Diffable, versionable rules | Not a CMS |
| Custom DAG | No Docker/Airflow for examiners | Would map 1:1 onto Prefect/Airflow operators |
| Optional LLM | Narrative only | Default path never depends on a paid API |

These choices maximise **reproducibility for evaluation** while still showing the architecture a platform team would later productionise (object storage Bronze, warehouse Silver/Gold, Feast/Vertex feature store, EventBridge/Kafka schedule topics, LangSmith/prompt registry).

---

## 8. Trade-offs worth flagging

- Embeddings are lexical. A production system should pin `all-MiniLM-L6-v2` or a commercial embedding with a model registry.
- Skill extraction is lexicon-based so it is inspectable for an assignment; a NER model would need its own version pin.
- RBAC is a demo switch, not SSO.
- Eventing is a function call representing a bus consumer.
- Synthetic data only — no real HR records.

None of these change the **control design**: gates, PIT features, HITL, DPDP purpose limitation, and versioned timeline diffs.

---

## 9. How to reproduce sample outputs

```text
python run_pipeline.py
streamlit run app/streamlit_app.py
```

Expect: three Silver employees, one quarantine (EMP-4000), three v1 plans, three v2 plans after the crunch, JSONL logs, DuckDB warehouse, vector collections.

---

## 10. Conclusion

The prototype is a complete, governed path from messy multi-source L&D inputs to auditable draft plans and moving timelines. It is deliberately conservative on employment decisions: the model may sequence Kafka before `payctl`, but it may not promote Rahul or fail a probationer. That boundary is the core CONOPS of an enterprise AI system in HR-adjacent domains.
