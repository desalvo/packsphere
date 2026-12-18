# Coda globale, limite upload e quote storage

Default: 4 job concorrenti, upload massimo 500 MiB, ingresso nginx 1.500 MiB, quota di 5 GiB per utente non amministratore, quota illimitata per admin. Impostazioni persistenti tramite `/api/admin/settings/limits`, quota individuale tramite `/api/admin/users/{id}/quota`; null indica illimitata.

Attualmente la coda gestisce i backup asincroni richiesti con `POST /api/admin/jobs/backup`; avviare `packsphere-queue`. Le operazioni di pubblicazione e upload rimangono sincrone, quindi non tutti i job sono ancora stati migrati. Servono lease/recovery per i job bloccati dopo crash. L'ammissione distribuita è prevista per PostgreSQL, non per SQLite.

Il wizard imposta il limite nginx Ingress, ma modificare il limite API non aggiorna automaticamente un Ingress già esistente. Per aggiornamenti di database esistenti applicare prima `migrations/0003_jobs_quotas_limits.sql`.


PackSphere r189: PostgreSQL `clock_timestamp()` is the authoritative lease clock across workers; SQLite uses the local clock for development only.
