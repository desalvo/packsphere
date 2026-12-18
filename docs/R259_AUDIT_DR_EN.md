# r259 — Audit reconciliation and disaster recovery checks

## Paginated audit reconciliation

Run `python -m packsphere.audit_cli reconcile-intents --limit 100` to identify requests with a durable intent but no recorded outcome. For subsequent pages, pass `--after-id` from `next_after_id` and `--through-id` from the initial `watermark`. The `has_more` field indicates another page. Use the same cutoff (`--before`) on all pages. The result `uncertain` does not prove failure or successful completion: investigate the application state before retrying an operation.

## Strict DR database identity

Use `--strict-activation --expected-postgres-database NAME` with PostgreSQL v3 HMAC evidence. The gate now rejects evidence identifying a different database before checking remote contents. This is a validation aid only: coordinated quiescence, external writer fencing, and real PostgreSQL/POSIX/S3 recovery drills remain necessary.
