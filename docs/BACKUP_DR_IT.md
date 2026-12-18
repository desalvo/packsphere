# Backup, replica e disaster recovery

PackSphere 0.1.0-r22 esporta il database in modo consistente: PostgreSQL con `pg_dump -Fc`, SQLite con backup online. Sono inclusi i metadati SQL (utenti, tenant, accounting, catalogo); **non** sono inclusi file esterni, immagini OCI, generazioni APT/RPM, chiavi GPG, Secret e archivio WAL. Questi elementi richiedono backup indipendenti. Non è ancora un sistema di HA automatico o ripristino point-in-time.

## Storage e operazioni

Local/NFS/CephFS: percorso predefinito `<storage_root>/backup`, configurabile con `PACKSPHERE_BACKUP_PATH`. S3/Ceph RGW: bucket configurato e prefisso `PACKSPHERE_BACKUP_PREFIX` (predefinito `backup`). Retention tramite `PACKSPHERE_BACKUP_RETENTION_DAYS` (predefinito 30). SHA-256 verificato al download; accesso riservato agli admin. Per backup sicuri predisporre cifratura, TLS, backup off-site e permessi stretti.

Dashboard amministrativa: creazione manuale, elenco, download, cancellazione e cleanup. API: `POST /api/admin/backups`, `GET /api/admin/backups`, `GET /api/admin/backups/{id}/download`, `DELETE /api/admin/backups/{id}`, `POST /api/admin/backups/cleanup?dry_run=true|false`.

## Schedulazione

Su Kubernetes modificare il CronJob in `deploy/kubernetes.yaml` (02:00 ogni giorno), abilitare `PACKSPHERE_BACKUP_ENABLED=true` e condividere il PVC. Docker Compose: invocare `docker compose --profile backup run --rm backup` da cron o systemd timer. Runner una tantum: `packsphere-backup --once`. Evitare job concorrenti. La schedulazione si modifica per ora tramite orchestratore: le impostazioni API sono consultabili ma non modificabili in persistenza.

## Replica verso altre istanze

Impostare `PACKSPHERE_BACKUP_PEER_URLS='["https://secondario.example"]'` e `PACKSPHERE_BACKUP_PEER_TOKEN` (almeno 32 caratteri) su mittente e destinatario. Il worker invia i backup via HTTPS con token, controllo SHA-256 e deduplicazione per nome. È una **replica asincrona di backup**, non replica streaming PostgreSQL e non HA active-active. Limitare l'accesso al peer con firewall e NetworkPolicy.

## Ripristino e failover

1. Fermare scritture e worker, isolando l'istanza primaria guasta.
2. Verificare checksum, recuperare database e separatamente blob, OCI, metadati filesystem, chiavi e configurazioni da un punto coerente.
3. Ripristinare PostgreSQL con `pg_restore` su DB nuovo oppure SQLite a servizio fermo, provando prima in ambiente isolato.
4. Verificare tenant, permessi, ledger, repository, OCI, download e consistenza.
5. Riattivare servizi e cambiare manualmente DNS/Ingress. Promozione automatica, replica WAL, RPO/RTO garantiti e fencing automatico **non sono ancora implementati**.

Un backup può definirsi ripristinabile solo dopo un test completo che comprenda anche i dati esterni al database.

### r106: blocco di sicurezza per il recupero delle pubblicazioni mirror
Un writer rifiuta una nuova pubblicazione quando il puntatore `CURRENT`
preesistente non corrisponde ai metadati verificati in `state.json`. Una
verifica PostgreSQL fallita dopo lo swap blocca quindi i writer successivi.
Fermare tutti i writer, esaminare i lease della coda e usare
`packsphere-mirror-reconcile` per la verifica offline; la riconciliazione dello
stato richiede esplicitamente `--writers-stopped`. Non è fencing fisico su
CephFS/NFS. La fsync della directory dopo lo swap avviene ora all'interno
della barriera PostgreSQL, prima del controllo del lease in uscita.
Servono ancora prove reali di isolamento multinodo.

### r112: artefatto di sicurezza per la configurazione dei bucket S3

`packsphere.s3_bucket_configuration.capture(client, bucket, output_path)` esporta policy, versioning, lifecycle, cifratura lato server, blocco accesso pubblico e ownership controls in JSON esclusivo con permessi 0600 e checksum SHA-256. L'esportazione fallisce se non può leggere le impostazioni richieste. `verify(path)` controlla struttura e checksum; `restore(client, bucket, path)` è una semplice anteprima senza modifiche salvo `apply=True`. Il ripristino automatico viene rifiutato se mancano impostazioni o se il target è già configurato. Il ripristino non è atomico e richiede una verifica separata sul provider. Non copre ACL, notifiche, replica, policy IAM esterne, object lock e ripristino coordinato integrale. Arrestare tutti i writer per acquisizioni coerenti.
