# r255 — Audit and recovery policy

- HTTP mutations under `/api/tenants/`, `/api/admin/`, and `/api/me/` require a committed audit intent before dispatch. If audit storage is unavailable the API returns 503. This intent is a separate transaction, **not** proof of atomic auditing for the subsequent business mutation.
- `recovery_readiness --strict-activation` requires authenticated attestation, live PostgreSQL checks, authenticated PostgreSQL content comparison, live S3 inspection and, when attested, independent bucket configuration checks. Operator checkboxes cannot substitute remote evidence.
- Actual writer fencing, secrets verification, operator approval, multi-node testing and coordinated atomicity are still outstanding.
