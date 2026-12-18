# Architettura storage: locale, NFS, CephFS e S3/Ceph RGW

PackSphere supporta artefatti generici con indirizzamento SHA-256, separati per tenant.

| Backend | File generici | Metadati e generazioni APT/RPM | Registro OCI |
|---|---|---|---|
| Locale | Supportato | Supportato, un writer | Supportato, un writer |
| NFS con mount POSIX | Supportato | Supportato con lock/rename POSIX affidabili | Supportato con lock POSIX affidabili |
| CephFS con mount POSIX | Supportato | Supportato con lock/rename POSIX affidabili | Supportato con lock POSIX affidabili |
| S3 e Ceph RGW | Supportato con verifica SHA-256 | Richiede staging POSIX; pubblicazione nativa S3 da sviluppare | Richiede storage POSIX; backend OCI S3 da sviluppare |

**La tabella non costituisce certificazione per la produzione.** Le chiavi degli oggetti sono `tenants/<tenant_id>/blobs/sha256/<prefisso>/<sha256>`, indipendenti dai nomi caricati. I download verificano SHA-256; la cifratura lato server S3 predefinita è AES256. Verificare che Ceph RGW supporti la configurazione scelta.

Il wizard permette di impostare `PACKSPHERE_STORAGE_BACKEND=local|nfs|cephfs|s3`. Per S3 impostare `PACKSPHERE_S3_BUCKET`, `PACKSPHERE_S3_ENDPOINT_URL` (HTTPS), `PACKSPHERE_S3_REGION`; credenziali tramite identità di workload o Secret Kubernetes, mai nel repository. Consultare `STORAGE_EN.md` per tutte le variabili.

NFS e CephFS devono essere montati dall'amministratore. In Kubernetes usare una StorageClass ReadWriteMany con supporto a lock POSIX, rename atomico e fsync; in Docker/Podman montare una directory host con bind mount. Lo storage locale ReadWriteOnce richiede un solo writer.

**Ancora da completare:** scelta/migrazione backend per singolo tenant, pubblicazione totalmente S3-native di repository e immagini OCI, backup/restore, quote atomiche concorrenti, verifica multi-pod e failover. Se si usa S3, la memorizzazione degli indici e degli artefatti OCI richiede ancora un volume POSIX persistente.
