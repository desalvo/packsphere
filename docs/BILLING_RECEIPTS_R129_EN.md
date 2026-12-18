# Manual external receipt evidence (r129)

The `GET/POST /api/tenants/{slug}/billing/drafts/{draft_id}/receipts` endpoints record operator-declared external receipt references for reviewed drafts only. Amounts use currency minor units; external references are tenant-scoped and idempotent. SHA-256 integrity validation fails closed on tampering. The system does not charge, verify or receive payments, issue fiscal invoices or provide banking evidence. Actual settlement requires independent verification.

