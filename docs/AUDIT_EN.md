# Audit — Administrator Guide

PackSphere records privileged API reads and API mutations, including failed login attempts, in the PostgreSQL `audit_records` table. Only platform administrators can query, export, configure or purge records. Sensitive request bodies, authentication tokens and query-string parameters are not retained. Event times are UTC. Administrative access to the audit query itself is not logged to prevent self-referential growth.

Default retention is **365 days** and default pagination is **10 records per page** (maximum 100). Both defaults are persisted in `server_options` and can be changed under **Administration → Audit**.

API endpoints (administrator Bearer token required):

- `GET /api/admin/audit?page=1&page_size=10&q=...&outcome=denied&actor_id=...&tenant_id=...&action=...&since=...&until=...`
- `GET /api/admin/audit/settings`
- `PATCH /api/admin/audit/settings` with JSON `{"retention_days":365,"page_size":10}`
- `GET /api/admin/audit/export` exports up to 10,000 filtered rows as CSV.
- `POST /api/admin/audit/purge?dry_run=true` previews expired records; `dry_run=false` removes up to 500 records per call.

Automatic purge is executed by `packsphere-audit --once` daily via Kubernetes CronJob or by the dedicated Compose maintenance service. The scheduled backup runner also purges expired audit records after successful backup runs, but audit retention must not depend on backups being enabled. For native systemd installs, schedule `packsphere-audit --once` daily. Use `migrations/0007_audit.sql` when upgrading an existing PostgreSQL schema.

## Operational security

This first audit implementation is best-effort: a database write failure is logged but does not block the main operation. For regulated or high-assurance service operation, add fail-closed handling for privileged changes, immutable off-site audit forwarding, retention holds and a trusted proxy strategy for accurate client IPs. The client IP currently reflects the connected peer, which may be an Ingress proxy. Audit read and export attempts need dedicated tracing before production certification.


## r173 — CLI operativa audit amministrativo
La gestione audit dispone di una CLI autonoma (`python -m packsphere.audit_cli`) con `stats`, `list`, `export` e `prune`. Supporta filtri tenant, esito e date con fuso orario. I CSV sono creati in modo esclusivo con permessi privati; la retention usa anteprima salvo `--confirm`. Si completa il workflow applicativo di consultazione, esportazione e retention, non l’audit transazionale globale.
