# Administrative billing document (r128)

PackSphere exports a deterministic non-fiscal JSON statement only for a reviewed and non-void tenant billing draft, through `GET /api/tenants/{slug}/billing/drafts/{draft_id}/document.json`. Existing tenant authorization applies. The response contains a canonical payload checksum, the draft's immutable digest and the review-chain head; a second SHA-256 header covers the downloaded bytes. Corrupted drafts or review histories fail closed.

The exported statement is **not a tax invoice**, does not carry a payable instruction and does not trigger a collection. A voided draft may no longer be exported. No payment provider, fiscal numbering or settlement ledger is implemented by this feature.
