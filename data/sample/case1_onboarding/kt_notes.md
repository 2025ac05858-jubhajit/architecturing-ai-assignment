# KT: payments-status service (adhoc)
employee_id: EMP-1001
event_ts: 2025-12-05T11:00:00+05:30
author: SME-044

Handover from departing contractor. Service owns Kafka topic pay.evt.status.v2.
Deploy via Jenkins job `pay-ci/payments-status`. Use `payctl schema dry-run`.
Do not bounce the v1 consumer. Tracing goes to Jaeger cluster `obs-pay`.
