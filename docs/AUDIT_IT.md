# Audit — Guida amministratore

PackSphere registra nel database PostgreSQL le modifiche effettuate attraverso le API, le letture amministrative sensibili e gli accessi falliti. Soltanto gli amministratori della piattaforma possono consultare, ricercare, esportare, configurare o ripulire il registro. Non vengono memorizzati i body delle richieste, le credenziali, i token o i parametri della query string. Le date sono in UTC.

La retention predefinita è di **365 giorni**; la paginazione iniziale è di **10 record** (massimo 100). Entrambe le impostazioni sono persistenti e configurabili in **Amministrazione → Audit**.

Endpoint amministrativi: `GET /api/admin/audit` con filtri su periodo, attore, tenant, azione, esito e ricerca testuale; `GET/PATCH /api/admin/audit/settings`; `GET /api/admin/audit/export` (CSV, massimo 10.000 record); `POST /api/admin/audit/purge?dry_run=true|false` per anteprima e cancellazione a blocchi di 500 righe.

La pulizia automatica avviene ogni giorno con `packsphere-audit --once`, tramite CronJob Kubernetes o servizio Compose dedicato, indipendentemente dai backup. In caso di installazione nativa pianificare il comando con systemd timer/cron. Aggiornando un database PostgreSQL esistente applicare `migrations/0007_audit.sql`.

## Limiti di sicurezza

La scrittura dell'audit in questa versione è best-effort: un guasto al database audit non interrompe l'operazione applicativa. Prima dell'esposizione pubblica è necessario prevedere audit fail-closed per le operazioni critiche, inoltro immutabile off-site, vincoli legali alla retention e corretta gestione degli IP di origine attraverso proxy fidati. L'IP registrato può essere quello dell'Ingress.


## r173 — CLI operativa audit amministrativo
La gestione audit dispone di una CLI autonoma (`python -m packsphere.audit_cli`) con `stats`, `list`, `export` e `prune`. Supporta filtri tenant, esito e date con fuso orario. I CSV sono creati in modo esclusivo con permessi privati; la retention usa anteprima salvo `--confirm`. Si completa il workflow applicativo di consultazione, esportazione e retention, non l’audit transazionale globale.
