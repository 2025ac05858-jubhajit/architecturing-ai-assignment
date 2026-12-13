# Week-1 unsaid expectations — EMP-1001 Priya Sharma
event_ts: 2025-12-08T18:00:00+05:30
author: MGR-018 (reporting manager)
source: first-week check-in notes

## Undocumented handoffs
- The Jenkins `pay-ci` Groovy pipelines are not in the formal JD. New joiners are expected to add a unit-test stage by day 10.
- On-call wiki pages for `payments-status` are stale (last edit March 2024). Shadow on-call still uses them.
- Team CLI `payctl` is the only supported way to dry-run schema changes.

## Informal stakeholder expectations
- Treasury ops expects a Slack handshake in `#treasury-schema` before any migration, even in non-prod.
- Legacy quirk: payment-status topic `pay.evt.status.v2` still has a v1 poison-pill consumer that must not be restarted casually.

## Skills surfaced
payctl, jenkins, groovy, ci-cd, on-call, runbooks, treasury-ops, schema-change-protocol, kafka
