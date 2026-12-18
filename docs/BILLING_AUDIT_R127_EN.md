# Billing administrative audit r127

The authenticated tenant-scoped `GET /api/tenants/{slug}/billing/audit` endpoint verifies every saved non-fiscal draft and its append-only review chain, returning a deterministic SHA-256 manifest, states and event counts. `GET /api/tenants/{slug}/billing/audit.csv` exports the same data with a content digest and watermark. Specify `through_id` to replay an audit for a fixed draft set; review state can still change after export and is rechecked on every request. Invalid documents or review chains fail closed; exports are bounded to 10,000 drafts. These are NOT invoices, receipts or proof of payment; no payment provider is connected. Access obeys existing tenant RBAC. Real financial reconciliation, fiscal issuing and settlement remain open.


## r173 — CLI operativa audit amministrativo
La gestione audit dispone di una CLI autonoma (`python -m packsphere.audit_cli`) con `stats`, `list`, `export` e `prune`. Supporta filtri tenant, esito e date con fuso orario. I CSV sono creati in modo esclusivo con permessi privati; la retention usa anteprima salvo `--confirm`. Si completa il workflow applicativo di consultazione, esportazione e retention, non l’audit transazionale globale.
