# Durable security preflight (r134)

High-risk administrative and credential-changing HTTP mutations now require a successfully committed `security.preflight` audit intent **before dispatch**. If writing the intent fails, the API returns HTTP 503 and the endpoint is not dispatched. The existing outcome audit remains in place, and may still log its own failure.

The preflight is **not** an atomic audit/business transaction; it does not prove the final result and does not cover all application mutations or background workers. Existing request audit retention and access controls apply. Operators should investigate preflight/outcome discrepancies and database outages. Do not treat this as full regulatory audit certification.


## r173 — CLI operativa audit amministrativo
La gestione audit dispone di una CLI autonoma (`python -m packsphere.audit_cli`) con `stats`, `list`, `export` e `prune`. Supporta filtri tenant, esito e date con fuso orario. I CSV sono creati in modo esclusivo con permessi privati; la retention usa anteprima salvo `--confirm`. Si completa il workflow applicativo di consultazione, esportazione e retention, non l’audit transazionale globale.
