# Audit amministrativo billing r127

L'endpoint autenticato per tenant `GET /api/tenants/{slug}/billing/audit` verifica tutte le bozze non fiscali e la catena delle revisioni, producendo un manifest SHA-256 deterministico con stati e conteggio eventi. `GET /api/tenants/{slug}/billing/audit.csv` esporta i dati con digest e watermark. Il parametro `through_id` fissa l'insieme delle bozze, ma le revisioni successive vengono sempre riverificate. Documenti e catene alterati bloccano l'intera esportazione; limite 10.000 bozze. NON si tratta di fatture, ricevute o attestazioni di pagamento. L'accesso rispetta RBAC e isolamento tenant. Emissione fiscale, pagamenti e riconciliazione finanziaria reale restano aperti.


## r173 — CLI operativa audit amministrativo
La gestione audit dispone di una CLI autonoma (`python -m packsphere.audit_cli`) con `stats`, `list`, `export` e `prune`. Supporta filtri tenant, esito e date con fuso orario. I CSV sono creati in modo esclusivo con permessi privati; la retention usa anteprima salvo `--confirm`. Si completa il workflow applicativo di consultazione, esportazione e retention, non l’audit transazionale globale.
