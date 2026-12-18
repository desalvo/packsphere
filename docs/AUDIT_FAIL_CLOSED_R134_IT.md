# Preflight di audit durevole (r134)

Le mutazioni HTTP amministrative e quelle relative a credenziali richiedono ora un intento `security.preflight` registrato e confermato **prima dell'esecuzione**. Se la registrazione fallisce, l'API restituisce HTTP 503 senza eseguire l'endpoint. Rimane l'audit degli esiti, che può a sua volta incontrare errori.

Il preflight **non** è una transazione atomica con l'operazione di business: non certifica l'esito, non copre tutte le mutazioni e i worker in background. Si applicano le regole esistenti di retention e accesso. Occorre investigare divergenze tra preflight ed esito e guasti del database. Non costituisce una certificazione integrale dell'audit.


## r173 — CLI operativa audit amministrativo
La gestione audit dispone di una CLI autonoma (`python -m packsphere.audit_cli`) con `stats`, `list`, `export` e `prune`. Supporta filtri tenant, esito e date con fuso orario. I CSV sono creati in modo esclusivo con permessi privati; la retention usa anteprima salvo `--confirm`. Si completa il workflow applicativo di consultazione, esportazione e retention, non l’audit transazionale globale.
