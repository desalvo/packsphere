# Osservazione oraria gestita dello storage (r325)

Il servizio registra una fotografia dello storage logico dei file generici più i
blob OCI POSIX confermati, inclusi repository annidati. È un'approssimazione per
ora UTC, non l'integrale esatto dei byte nel tempo. Non certifica consumi S3 fisici
o pagamenti e non va presentato come billing temporale esatto.

## Flusso operativo completo

1. Inizializzare lo schema tramite l'installazione API e configurare lo stesso DB
   e la stessa directory storage dell'API; il worker non crea o migra lo schema.
2. Eseguire una preview senza scritture:
   `packsphere-storage-metering --dry-run --limit 1000`.
3. Eseguire un passaggio: `packsphere-storage-metering-worker --once`.
4. Abilitare uno dei servizi sotto, dopo aver verificato la politica di accounting.
5. Controllare `recorded`, `already_recorded`, `scanned`, `pages` e `hour_utc` nel
   report JSON/log. Un errore di integrità produce failure, non un replay riuscito.

Ogni passaggio usa un'ora UTC e un watermark massimo degli ID tenant fissati
all'inizio. I nuovi tenant oltre quel watermark attendono il passaggio successivo.
Le pagine hanno dimensione configurabile 1-10000. Ogni tenant commette insieme
ledger e outbox; dopo un errore, i tenant precedenti restano confermati e il retry
ne verifica le coppie senza riaddebitare. Un replay conserva la prima osservazione
anche se lo spazio è cambiato. Coppie mancanti/corrotte richiedono indagine, non
vengono saltate silenziosamente.

Su PostgreSQL si usa il clock DB e il lock di admission tenant prima dell'inventario.
La validazione multinodo reale resta da eseguire. Il worker può usare
`PACKSPHERE_RECOVERY_WRITER_FENCING_RESOURCE` con lo stesso valore degli altri writer:
configurare esplicitamente la variabile nel container o nel file ambiente systemd.
Il fencing è cooperativo, non blocca writer esterni e richiede PostgreSQL.

## Attivazione esplicita

- Compose: `docker compose --profile metering up -d storage-metering` (o equivalente
  Podman Compose). Il volume storage è letto in sola lettura; il DB riceve gli eventi.
- Kubernetes: personalizzare namespace, Secret `packsphere-env`, PVC `packsphere-data`
  e immagine nel file `deploy/storage-metering-cronjob.yaml`. Il CronJob è sospeso
  per default. Dopo validazione, impostare `suspend: false` e applicarlo autonomamente.
  Esecuzione ogni cinque minuti, `Forbid` e deadline impediscono accumuli del controller.
  I vincoli RWO/RWX e la disponibilità dello storage sui nodi restano dell'installazione.
- Linux nativo: unità opzionale `packaging/packsphere-storage-metering.service`,
  inclusa dal builder DEB/RPM. Richiede utente/gruppo `packsphere`, file ambiente
  `/etc/packsphere/packsphere.env` e virtualenv `/opt/packsphere/venv` dell'installazione.
  Non viene abilitata automaticamente. Usa filesystem protetto in lettura e DB remoto.

Il loop poll ogni 300 secondi ripete l'osservazione della stessa ora in modo
idempotente; non inventa campioni delle ore perse durante downtime. SIGTERM/SIGINT
fermano il loop dopo il passaggio corrente; le attese sono interrompibili. Errori
in modalità continua vengono registrati e ritentati; `--once` fallisce con codice
non-zero. Per root storage assente o symlink diretto, il passaggio è rifiutato.

## Compatibilità e cronologia

La CLI prima della r325 etichettava per default lo storage corrente come ora
precedente. La r325 usa l'ora corrente. L'API Python `sample_hour` conserva la
compatibilità delle etichette storiche, ma la CLI le richiede esplicitamente:

`packsphere-storage-metering --hour 2026-10-22T10:00:00Z --allow-historical-approximation --limit 1000`

Questo NON ricostruisce dati passati: osserva lo spazio corrente con un'etichetta
storica deliberata. Il risultato esplicita il limite; se `next_after_tenant` non è
null, continuare con `--after-tenant ID`. Non usarlo come catch-up automatico.
L'API Python ora espone paginazione: i chiamanti devono leggere `next_after_tenant`
o usare `sample_current_hour`, che esaurisce automaticamente le pagine.

B11 è implementata come workflow locale gestito; resta aperta per misura temporale
esatta e collaudo live PostgreSQL/S3/deployment. Nessun server reale è stato modificato.
