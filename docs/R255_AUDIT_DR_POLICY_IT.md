# r255 — Audit e recovery, criteri di sicurezza

- Le mutazioni HTTP sotto `/api/tenants/`, `/api/admin/` e `/api/me/` richiedono un intent audit durabile prima dell’esecuzione. In caso di indisponibilità dell’audit l’API restituisce 503, senza dispatch della mutazione. L’intent è una transazione separata, **non** prova di atomicità dell’evento finale con la modifica applicativa.
- `recovery_readiness --strict-activation` richiede attestazione autenticata, verifica live PostgreSQL, confronto autenticato dei contenuti PostgreSQL, verifica remota S3 e, quando presente, confronto della configurazione del bucket. Le dichiarazioni manuali non soddisfano questi requisiti.
- Prima dell’attivazione sono comunque necessari isolamento effettivo dei writer, controllo dei segreti, approvazione e collaudi multinodo. Questa revisione **non** realizza il recovery atomico distribuito.
