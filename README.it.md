## r263 — DR regression alignment

Strict activation retains fail-closed independent-input preflight. Updated four legacy evidence tests to supply required HMAC key and added explicit no-I/O regression for missing authentication. Audit/DR global certification remains open.


#### Registro ricevute per tenant (r226)
`GET /api/tenants/{slug}/billing/receipts/ledger?limit=100` restituisce una pagina di evidenze amministrative non fiscali con digest SHA-256. Riutilizzare `through_id` nelle pagine successive e avanzare `after_id` tramite `next_after_id`. Verifica offline: `packsphere.billing_receipt_ledger.verify_page(document)`. Non è una prova bancaria di pagamento né una firma digitale.


### r227 — Limite temporale lease e finalizzazione heartbeat
I lease scaduti esattamente al termine sono recuperabili; i worker arrestano il rinnovo prima della finalizzazione e non dichiarano successo se il thread non termina.

### r228 — Arresto controllato worker e conferma della pubblicazione
Il worker gestisce SIGTERM/SIGINT senza prendere ulteriori job e completa quello in corso. Prima di pubblicare mirror e repliche OCI ricontrolla il lease PostgreSQL. I report riportano `completed` solo dopo la conferma dello stato terminale del job. Una perdita del lease lascia un risultato incerto, da riconciliare: non costituisce fencing fisico dello storage distribuito.

PackSphere r234: export and verify tenant-scoped audit evidence offline with `python -m packsphere.audit_cli evidence FILE --tenant ID --hmac-key-file KEY` and `verify-evidence FILE --hmac-key-file KEY --require-authentication`. This is an administrative audit evidence feature, not a certification of complete transactional coverage.

### r244 — Immutable non-fiscal draft lifecycle

The tenant-scoped draft list now supports `after_id`, `through_id` and `limit` (1–500), providing stable, bounded cursor pagination. `GET /api/tenants/{slug}/billing/drafts/{draft_id}` retrieves one stored immutable preview and returns 404 if absent or from another tenant. Both routes verify stored document integrity on read. Previews remain non-payable and non-fiscal. No changes to existing stored records or schema are required.

### r245 — PostgreSQL recovery content evidence
Read-only REPEATABLE READ logical row digests on four core tables, signed reference HMAC, offline destination comparison, strict allowlist and fail-closed mismatch handling. This does not perform or certify atomic POSIX/S3 recovery; a quiesced source and real PostgreSQL validation remain required.

### r246 — Complete PostgreSQL logical recovery evidence
The PostgreSQL DR evidence CLI supports `capture --all-tables` for all public application tables with authenticated full-inventory comparison and automatic rejection of missing/extra tables. Previous four-table v1 evidence remains supported. Source capture requires writer quiescence; neither POSIX/S3 consistency nor external failover is certified.
