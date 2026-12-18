# Recupero schedulato pubblicazioni (POSIX)

Usare `packsphere-publication-scheduler --once` per l'anteprima e `--once --apply-verified` per confermare **soltanto** gli artefatti già pubblicati che superano le verifiche rigorose di metadati e contenuti. Non vengono creati o cancellati blob e non si ricostruiscono metadati assenti. In esecuzione singola il codice di uscita 2 segnala anomalie irrisolte.

Le opzioni comprendono `--age-seconds` (minimo 60, default 3600), `--limit` (1–10000), `--tenant-id`, `--oci-only` oppure `--generic-only`, e `--interval-hours` (1–720). Un budget di scansione è condiviso fra file generici e OCI. I record incerti restano disponibili per l'analisi manuale.

Docker Compose comprende un servizio dedicato per POSIX. Kubernetes comprende un CronJob **opzionale** che richiede adattamento del PVC condiviso, del Secret PostgreSQL e delle impostazioni del deployment. Non abilitarlo su S3. Provare prima anteprima e connettività al database.

**Ripartizione equa (r62):** Se entrambe le categorie sono abilitate, il limite globale viene distribuito fra artefatti generici e OCI. Per limiti dispari la posizione aggiuntiva alterna per giorno UTC. Le opzioni `--generic-only` e `--oci-only` assegnano tutto il budget a una sola categoria. Con limite uno, le categorie si alternano giornalmente. I test multi-tenant su PostgreSQL reale restano necessari.

Dalla r105, perdite di lease o DB dopo lo swap implicano pubblicazioni incerte da riconciliare, senza rollback distruttivo automatico.

## r110: finalizzazione dello stato dentro la barriera del lease

Il puntatore `CURRENT` e `state.json` sono scritti in modo durevole mentre la
barriera PostgreSQL della pubblicazione e attiva. La proprieta del job viene
verificata nuovamente dopo entrambe le scritture. Se il controllo fallisce,
`.publication-intent.json` rimane presente ed e necessaria la riconciliazione
offline; non viene effettuato un rollback automatico dei dati visibili.
Questa protezione non costituisce fencing fisico di un writer isolato su CephFS/NFS.
