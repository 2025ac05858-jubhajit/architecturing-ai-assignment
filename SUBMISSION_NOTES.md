# Submission notes

## You must complete manually

1. **Cover page identity** in `reports/architecture_pipeline_report.md` (and regenerate PDF if you change it):
   - Name
   - Roll number / enrolment ID
   - Programme (M.Tech)
   - Submission date (from the course announcement — not in the brief)
2. **≤5 minute demo video** — follow `DEMO_WALKTHROUGH.md`. This repository does not contain a recording.
3. **Optional LLM key** if you want the narrative-rewrite path on camera. Offline templates are sufficient.
4. **Bundle**
   - Prefer a zip **under 8 MB**: exclude `venv/`, `__pycache__/`, `.env`, and bulky `outputs/` if needed (evaluators can regenerate outputs with `python run_pipeline.py`).
   - If over 8 MB, upload a Google Drive folder and share with **all professors and learning facilitators** for this subject. Put the link in a short `DRIVE_LINK.txt` at the repo root.
5. Confirm Drive sharing list and deadline from the **assignment announcement**.

## Regenerating the PDF after editing the cover

```powershell
python scripts/build_report_pdf.py
```
