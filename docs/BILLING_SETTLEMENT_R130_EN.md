# Administrative settlement reconciliation (r130)

`GET /api/tenants/{slug}/billing/drafts/{draft_id}/settlement` returns a tenant-scoped, read-only statement that combines the SHA-256-verified billing draft, the verified review event chain and the verified manual external receipt records. The response includes the original digest references and its own canonical SHA-256 digest. Status values include `draft`, `void`, `no_evidence`, `partially_recorded`, `fully_recorded`, `over_recorded` and `currency_review_required`.

Amounts are integer minor units for EUR and are **administrative figures only**. Non-EUR evidence is kept separate (by currency), never converted or silently added to EUR. Over-recorded amounts are reported explicitly. Evidence tampering blocks the whole response. All views require tenant authorization; missing drafts and integrity failures fail closed.

**Limitations:** This does not verify banking events, capture payments, issue a fiscal invoice, settle debts or make any document payable. A `fully_recorded` response means matching **operator-entered evidence**, not money collected. Real provider integrations, external webhooks, trusted statement imports and tax-compliant invoicing remain open.
