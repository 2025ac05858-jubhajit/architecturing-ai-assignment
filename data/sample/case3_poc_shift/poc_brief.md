# PoC brief — Internal Knowledge Assistant (temporary assignment)
employee_id: EMP-3112
poc_id: POC-BEDROCK-01
event_ts: 2025-12-04T11:00:00+05:30
target_stack: aws-lambda, serverless, iam, bedrock, genai, prompt-design, guardrails, api-gateway
deadline: 2025-12-24
demo_date: 2025-12-24
window_weeks: 3
urgency: high

## Goal
Build a 3-week Proof of Concept: a React page that calls an AWS Lambda function which invokes Amazon Bedrock to answer internal runbook questions. Guardrails must refuse HR PII queries.

## Constraints
- Aisha remains a frontend engineer; this is a short-notice stack shift, not a role change.
- Delivery window is tight because the Q4 innovation forum is on 24 Dec 2025.
- IAM must be least-privilege. No long-lived keys in the UI.

## Success for L&D (not for feature leakage)
Training success is ramp-up and a scored demo against the rubric.
PoC commercial success is out of scope for the feature store.
