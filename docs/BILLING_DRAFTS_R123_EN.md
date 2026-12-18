# PackSphere billing drafts

## Immutable administrative billing drafts (r123)
Authenticated tenant writers may POST `/api/tenants/{slug}/billing/drafts` with an `Idempotency-Key` header and `start`, `end`, `plan`, `tax_rate` query parameters. The database records a SHA-256 validated non-fiscal snapshot, tenant-scoped idempotency and conflict detection. GET on the same path lists up to 100 recent drafts. These are **not invoices**, create no receivables, and cannot be charged or paid. Persisted records are not automatically adjusted after later usage changes.
