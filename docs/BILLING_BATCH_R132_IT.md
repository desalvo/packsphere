# PackSphere 0.1.0-r132 — Inserimento massivo degli incassi esterni

Inserimento atomico fino a 500 riferimenti di incasso esterni, con precondizione sul digest della revisione, isolamento tenant, ripetizione idempotente, rifiuto dei duplicati e persistenza tutto-o-niente. **Non** certifica pagamenti bancari né emette documenti fiscali.

`POST /api/tenants/{slug}/billing/drafts/{draft_id}/receipts/batch`

Header: `If-Match-Digest` (current review digest). JSON body: array of entries with `reference`, `amount_minor`, `currency`, `source`.
