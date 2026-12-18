# Architecting AI Systems – Assignment I

**End-to-End Data & Feature Pipeline for an AI-Enabled L&D Competency, Onboarding & Career Progression System**

AI **recommends and drafts**. Humans **review and approve**. The system never auto-approves promotions or fails probation.

## Quick start

```powershell
cd "Architecturing_AI_Assignment"
python -m venv venv
.\venv\Scripts\activate
pip install -r requirements.txt
python run_pipeline.py
streamlit run app/streamlit_app.py
```

Open the local Streamlit URL. Click **Run pipeline** if you did not already run the CLI. Walk **Quality gates → Feature store → Learning plans → Schedule recalc**.

## What is in this bundle

| Path | Purpose |
|---|---|
| `data/sample/` | Synthetic Cases 1–4 + schedule disruption event |
| `configs/` | Quality gates, feature registry, RBAC, catalogues, prompts |
| `src/` | Ingestion, quality, features, vector store, plan/schedule engines, orchestration |
| `app/streamlit_app.py` | Live demo UI |
| `reports/` | Architecture & pipeline report (Markdown + PDF) and `figures/` diagrams |
| `DEMO_WALKTHROUGH.md` | Timed script for the ≤5 min video **you record** |
| `outputs/` | Created at runtime (SQLite, DuckDB, plans, JSONL logs) |

## Four cases

1. **Priya Sharma (EMP-1001)** — new-hire backend onboarding (resume, interview, JD, Week-1 unsaid notes).
2. **Rahul Mehta (EMP-2047)** — Senior Engineer → Tech Lead (appraisals, 360, target JD).
3. **Aisha Khan (EMP-3112)** — frontend engineer on a 3-week AWS Lambda + Bedrock PoC.
4. **Vikram Rao (EMP-4000)** — malformed record (missing JD version, Aadhaar/PAN/phone, conflicting feedback, contradictory leave) to prove quarantine.

## Tool choices (short)

Portable **Python** so evaluators need no cloud account. **SQLite** = Bronze/Silver/OLTP. **DuckDB** = OLAP warehouse. **TF-IDF vector store** with a collection API = document/vector layer (swap-in for Chroma). **Pydantic-style YAML gates**. **Streamlit** for the walkthrough. **Optional LLM** rewrite of narratives only (`LLM_PROVIDER` + API key); scores, dates, and approvals stay deterministic.

Full justification is in the report.

## Manual steps (student)

1. Fill the report cover: name, roll number, submission date.
2. Record the ≤5 minute demo using `DEMO_WALKTHROUGH.md`.
3. Optional: set `LLM_PROVIDER=openai` or `gemini` and an API key.
4. Zip the project **excluding** `venv/`, `outputs/` if oversized, `__pycache__/`. Keep under 8 MB, or upload to Drive and share with professors.

Do **not** commit `.env` with secrets.
