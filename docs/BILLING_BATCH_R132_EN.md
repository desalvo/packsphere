# PackSphere 0.1.0-r132 — External receipt batch

Atomic batch entry of up to 500 external receipt references, with review-digest precondition, tenant scoping, idempotent replay, duplicate rejection and all-or-nothing persistence. This is **not** bank payment verification or fiscal issuance.

`POST /api/tenants/{slug}/billing/drafts/{draft_id}/receipts/batch`

Header: `If-Match-Digest` (current review digest). JSON body: array of entries with `reference`, `amount_minor`, `currency`, `source`.
