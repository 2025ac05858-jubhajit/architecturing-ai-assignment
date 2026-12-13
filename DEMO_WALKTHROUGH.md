# Demo walkthrough (you record this — ≤ 5 minutes)

The prototype, data, and UI are already built. You only need to **screen-record with voiceover**.

Suggested tools on Windows: Xbox Game Bar (`Win + G`), OBS Studio, or Zoom “record locally”.

Before recording: `pip install -r requirements.txt`, then `streamlit run app/streamlit_app.py`. Use a 1280×720 or 1920×1080 window. Speak the bold lines.

---

## 0:00–0:25 — Framing

Open **Overview**.

> “This is a governed L&D pipeline for three employee journeys: new-hire onboarding, internal promotion, and a short-notice PoC stack shift. The AI drafts plans and rubrics. Humans approve. It never auto-approves promotion or fails probation.”

Point at the four cases in the table.

---

## 0:25–0:55 — Run the DAG

Go to **Run pipeline**. Leave the crunch checkbox **on**. Click **Run end-to-end pipeline**.

> “Batch DAG: ingest to Bronze, quality gates, Silver and vector index, unified feature store, plan and evaluation generation, then an event listener. Stage logs are JSONL with retries and quarantine counts.”

When metrics appear, mention Bronze / Silver 3 / Quarantined 1.

---

## 0:55–1:50 — Quality gates (pass vs quarantine)

Go to **Quality gates**. Select **EMP-4000**.

> “Case 4 is intentionally malformed. The gates catch missing JD version, DPDP-sensitive PII — Aadhaar, PAN, phone — sharp interview conflicts, stale rubric version, and leave that contradicts claimed study hours. The record is quarantined. It never reaches features or plans.”

Select **EMP-1001**.

> “Case 1 passes, is PII-masked, and is promoted to Silver with a content hash for provenance.”

---

## 1:50–2:25 — Feature store

Go to **Feature store**. Select EMP-1001, then EMP-2047.

> “Offline and online use the same compute_features function, pinned as feat-v1.2.0. For Priya you see resume–JD overlap, interview gap severity, and the Week-1 unsaid delta — tribal knowledge like payctl that is not in the formal JD. For Rahul, promotion readiness gap uses appraisals and 360 only — the committee decision is held out to prevent leakage. Approved leave would change capacity hours, not fitment scores.”

---

## 2:25–3:35 — Plans and rubrics (all three tracks)

Go to **Learning plans**.

**EMP-1001 v1** (if both versions exist, pick v1 first):

> “Onboarding plan is prerequisite-ordered: observability before Kafka, CI before payctl. Each module has a hands-on task, rubric ID, pass threshold, and a human reviewer — SME or manager. Sign-off is pending_human.”

**EMP-2047:**

> “Promotion track emphasises stakeholder management, mentoring, and system design. The evidence portfolio is reviewed by L&D for completeness only — not a promotion decision.”

**EMP-3112:**

> “PoC shift ramps a React engineer onto Lambda and Bedrock before the 24 December demo, with a guardrail evaluation because of DPDP.”

---

## 3:35–4:35 — Live schedule recalculation

Go to **Schedule recalc**. Cycle through the three timeline diffs.

> “We ingested a two-week release crunch that drops learning bandwidth from six hours a week to one and a half. Module dates and evaluation checkpoints shift. Prerequisite order is preserved. Each change is a new plan version with a stored diff — v1 to v2 — so we can roll back.”

Point at span-weeks expanding (for example 6 → ~18).

---

## 4:35–5:00 — Governance close

Go to **Governance / RBAC**. Switch role to **employee**, then **sme_assessor**.

> “Under India’s DPDP Act we apply purpose limitation and role-based views. Employees do not see raw interview notes. SMEs see only assigned evaluation context. Drift monitors open a review queue — they never silently raise the promotion bar.”

Stop recording.

---

## After recording

- Export MP4 (keep small; 720p is enough).
- If the file is large, put video + this repo on Google Drive and share with all professors and learning facilitators listed in the announcement.
- Do not record secrets. Do not paste real employee data.
