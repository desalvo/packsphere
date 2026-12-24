# Local PostgreSQL failover drill

Run this optional drill under an unprivileged Linux account with PackSphere installed and the matching PostgreSQL server tools on `PATH`. Use a directory with room for two local database clusters. The command creates both clusters in a private temporary directory and accepts no DSN, host or data directory argument.

```sh
python tests/lab/postgres_failover.py --run
```

The drill starts a primary bound to loopback, seeds a standby with `pg_basebackup`, and waits for streaming replication with synchronous `remote_apply`. It submits two queue jobs and leases the first. After confirming replication, the harness stops its primary immediately, verifies that the old writer guard rejects further work and promotes the standby. It checks that an unexpired lease still blocks double admission, waits for expiry and lets another worker reclaim that job. The previous token must fail renewal, completion and publication checks. The new worker completes both jobs. The harness stops the remaining database and removes its temporary files before printing JSON.

A successful run measures one local stop-to-promotion interval. Application traffic routing, automatic election, host loss, network partitions, external writer isolation and old-primary reintegration require separate validation. The queue checks exercise the publication guard without publishing artifacts or running a real backup.

## Prova locale di failover PostgreSQL

Eseguire il comando indicato sopra con un utente Linux senza privilegi, PackSphere installato e gli strumenti server della stessa versione di PostgreSQL nel `PATH`. Occorre spazio temporaneo per due cluster. Lo script crea due istanze in una cartella temporanea privata e non accetta indirizzi esterni, DSN o directory dati esistenti.

La prova crea una replica con `pg_basebackup`, verifica la replica sincrona `remote_apply` e inserisce due lavori in coda. Assegna il primo, controlla la replica, arresta immediatamente il primario locale e promuove la seconda istanza. Verifica la perdita della sessione di scrittura originaria e il blocco delle assegnazioni concorrenti prima della scadenza del lease. Dopo la riassegnazione il vecchio token deve essere respinto per rinnovo, completamento e pubblicazione. Il nuovo worker completa entrambi i lavori. Lo script arresta il database rimasto e rimuove i dati temporanei prima di stampare il risultato JSON.

Il tempo misurato riguarda soltanto l’intervallo locale tra richiesta di arresto e promozione. Restano da verificare instradamento del traffico, elezione automatica, perdita di host, partizioni di rete, isolamento dei writer esterni e reintegro del vecchio primario. La prova controlla l’autorizzazione alla pubblicazione senza pubblicare artefatti o eseguire un backup applicativo.

## PostgreSQL and S3 restore drill

Use a disposable local PostgreSQL cluster with two empty databases and matching pg_dump, pg_restore and psql binaries on PATH. Set PACKSPHERE_TEST_POSTGRES_URL and PACKSPHERE_TEST_RESTORE_URL to distinct password-free postgresql+psycopg URLs on 127.0.0.1. Supply a temporary password via libpq if needed. Install the dev and s3 extras. Put Garage 2.1.0 on PATH. The workflow pins the executable checksum. The following command generates temporary access keys and buckets on loopback. It leaves test data in both disposable databases.

```bash
bash tests/lab/garage.sh python -m pytest -q -s tests/test_live_recovery.py
```

The test uses synthetic files, no other writers, no bucket encryption and a private local network. It verifies capture exclusion, restore into an empty database, refusal to overwrite it, loss of a successful S3 acknowledgement, a verified retry and application reads from the restored target. The two buckets share one Garage node.

## Ripristino con PostgreSQL e S3

Il comando sopra richiede un cluster PostgreSQL temporaneo con due database vuoti e distinti, client PostgreSQL compatibili e Garage 2.1.0 sul PATH. Impostare PACKSPHERE_TEST_POSTGRES_URL e PACKSPHERE_TEST_RESTORE_URL con URL postgresql+psycopg su 127.0.0.1 senza password. Installare gli extra dev e s3. Le chiavi e i bucket sono temporanei. Al termine restano dati in entrambi i database di laboratorio. La prova impiega file sintetici, un solo nodo Garage, nessuna cifratura del bucket e nessun altro servizio di scrittura. Verifica sia la ripresa dopo una conferma S3 persa sia le letture sul sistema ripristinato.
