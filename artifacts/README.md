# Snapshot artefacts from a successful pipeline run

These JSON files are copies of `outputs/plans/` so evaluators can inspect gates, features, plans, and timeline diffs **without running the pipeline**. Re-running `python run_pipeline.py` refreshes `outputs/` (not necessarily this folder).

| File | Stage |
|---|---|
| `gate_EMP-1001.json` | Quality gate PASS |
| `gate_EMP-4000.json` | Quality gate QUARANTINE (PII, JD version, conflicts, leave contradiction) |
| `features_EMP-*.json` | Unified feature store rows |
| `PLAN-EMP-*-v1.json` | Draft plans + evaluation rubrics (before crunch) |
| `diff_EMP-*.json` | Versioned timeline diffs after 6h -> 1.5h/week |
| `pipeline_run.jsonl` | Stage-level orchestration log |
| `last_run_summary.json` | Run inventory |
