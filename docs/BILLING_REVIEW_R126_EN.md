# Billing draft administrative review (r126)

PackSphere supports administrative (NON-FISCAL) review of immutable billing snapshots. The operation does not issue tax invoices, create receivables or initiate payment requests.

For an authorized tenant reader, `GET /api/tenants/{slug}/billing/drafts/{draft_id}/review` returns the draft state (`draft`, `reviewed` or `void`), the decision history and its SHA-256 chain head. Authorized tenant writers can `POST` to that route with query parameter `action=reviewed` or `action=void` and header `If-Match-Digest` equal to the latest chain head. Concurrent stale decisions are rejected (HTTP 409). Reviewed drafts may be voided; voided drafts are terminal. No editing of immutable billing snapshots occurs.

The append-only `billing_review_events` table is created by application database schema initialization; existing deployments should use their normal controlled schema rollout process. Every decision binds tenant, draft, actor and immutable document digest. Integrity failures cause a fail-closed response. PostgreSQL row locking serializes competing review writers. A database administrator remains capable of altering database records; this digest chain is NOT an externally anchored tamper-proof audit trail.

Only authorized tenant users can read reviews and tenant writers can change state. Real fiscal issuance and payment integration remain explicitly out of scope.
