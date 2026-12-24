# Local PostgreSQL failover drill

Run this optional drill under an unprivileged Linux account with PackSphere installed and the matching PostgreSQL server tools on `PATH`. Allow temporary storage for three clusters. The harness runs up to two servers concurrently on loopback TCP, with temporary credentials. It accepts no external DSN, host or data directory argument.

```sh
python tests/lab/postgres_failover.py --run
```

1. Seed a standby with `pg_basebackup` and verify streaming replication with synchronous `remote_apply`.
2. Disconnect the WAL receiver by temporarily clearing the standby's `primary_conninfo`. Both servers stay up. The harness checks that the sender and receiver disconnected, submits a PackSphere job, and observes its backend waiting in `SyncRep` with no response to the caller.
3. Reconnect with an eight-second minimum apply delay on the standby. Confirm receipt of the required WAL position and verify that the job is still invisible on the standby and the caller is still waiting. Remove the delay as soon as these checks pass. Require a successful response with exactly one job on both servers. The first read after acknowledgement must already see the queued row with the exact submitting transaction ID and an advanced replay position. The next synchronous enqueue must also cover the sampled global flush position before a lease is granted. That sample can include WAL generated after the first commit. The JSON reports the configured delay separately from the shorter observed wait and records WAL positions before and after the acknowledgement.
4. Enqueue a second job, lease the first, stop the primary immediately and promote the standby manually. Verify the old writer session loses its guard. A live lease must prevent double admission. After expiry and reassignment the old token must fail renewal, completion and publication checks. Complete both jobs under valid leases.
5. Seed a fresh replacement in a clean directory from the promoted primary. Confirm both completed jobs, then check synchronous replication of a new queue setting. The harness shuts down both remaining servers and removes temporary data before printing JSON.

The recorded interval measures the stop request through promotion on one machine. The replication interruption changes only the disposable standby configuration. The drill does not change firewall rules or simulate an independent host outage, a network partition, automatic election, application routing, external writer isolation or reuse of the failed primary's data directory. It checks publication authorization without publishing artifacts or running an application backup.

## Prova locale di failover PostgreSQL

Eseguire il comando indicato sopra con un utente Linux senza privilegi, PackSphere installato e gli strumenti server della stessa versione di PostgreSQL nel `PATH`. Occorre spazio temporaneo per tre cluster. Lo script avvia al massimo due server contemporaneamente su loopback TCP con credenziali temporanee. Non accetta indirizzi esterni, DSN o directory dati esistenti.

1. Creare la replica con `pg_basebackup` e verificare la replica sincrona `remote_apply`.
2. Scollegare il ricevitore WAL svuotando temporaneamente il parametro `primary_conninfo` della replica. Entrambi i server restano attivi. La prova verifica il distacco alle due estremità, inserisce un lavoro PackSphere e controlla che il backend resti in attesa `SyncRep` senza confermare l'operazione al chiamante.
3. Ricollegare il flusso impostando sulla replica un ritardo minimo di otto secondi per applicare le transazioni. Controllare che la replica abbia ricevuto i dati, che il lavoro sia ancora invisibile sulla replica e che il chiamante sia ancora in attesa. Rimuovere il ritardo appena completati i controlli e verificare la conferma con un solo lavoro su ciascun server. La prima lettura dopo la conferma deve già vedere la riga in coda con lo stesso identificativo della transazione e un avanzamento del replay. La seconda scrittura sincrona deve coprire anche la posizione globale di flush prima di assegnare il lavoro. Tale posizione può includere scritture successive al primo commit. Il JSON distingue il ritardo configurato dalla minore attesa osservata e registra le posizioni WAL prima e dopo la conferma.
4. Inserire un secondo lavoro, assegnare il primo, arrestare immediatamente il primario e promuovere manualmente la replica. Verificare che il vecchio writer perda la sessione e che un lease valido blocchi le doppie assegnazioni. Dopo la scadenza e la riassegnazione il vecchio token deve essere respinto per rinnovo, completamento e pubblicazione. Completare entrambi i lavori con lease validi.
5. Inizializzare una nuova replica in una directory vuota a partire dal primario promosso. Verificare entrambi i lavori completati e la replica sincrona di una nuova impostazione della coda. Lo script arresta i due server rimasti e rimuove i dati temporanei prima di stampare il risultato JSON.

Il tempo indicato misura soltanto l'intervallo tra richiesta di arresto e promozione sulla stessa macchina. L'interruzione interessa la sola configurazione della replica temporanea. La prova non modifica il firewall. Restano da verificare perdita di host indipendenti, partizioni di rete, elezione automatica, instradamento applicativo, isolamento dei writer esterni e riuso della directory dati del primario interrotto. Si controlla l'autorizzazione alla pubblicazione senza pubblicare artefatti o eseguire un backup applicativo.

## PostgreSQL and S3 restore drill

Use a disposable local PostgreSQL cluster with two empty databases and matching pg_dump, pg_restore and psql binaries on PATH. Set PACKSPHERE_TEST_POSTGRES_URL and PACKSPHERE_TEST_RESTORE_URL to distinct password-free postgresql+psycopg URLs on 127.0.0.1. Supply a temporary password via libpq if needed. Install the dev and s3 extras. Put Garage 2.1.0 on PATH. The workflow pins the executable checksum. The following command generates temporary access keys and buckets on loopback. It leaves test data in both disposable databases.

```bash
bash tests/lab/garage.sh python -m pytest -q -s tests/test_live_recovery.py
```

The test uses synthetic files, no other writers, no bucket encryption and a private local network. It verifies capture exclusion, restore into an empty database, refusal to overwrite it, loss of a successful S3 acknowledgement, a verified retry and application reads from the restored target. The two buckets share one Garage node.

## Ripristino con PostgreSQL e S3

Il comando sopra richiede un cluster PostgreSQL temporaneo con due database vuoti e distinti, client PostgreSQL compatibili e Garage 2.1.0 sul PATH. Impostare PACKSPHERE_TEST_POSTGRES_URL e PACKSPHERE_TEST_RESTORE_URL con URL postgresql+psycopg su 127.0.0.1 senza password. Installare gli extra dev e s3. Le chiavi e i bucket sono temporanei. Al termine restano dati in entrambi i database di laboratorio. La prova impiega file sintetici, un solo nodo Garage, nessuna cifratura del bucket e nessun altro servizio di scrittura. Verifica sia la ripresa dopo una conferma S3 persa sia le letture sul sistema ripristinato.

## Revoking direct writer permissions

The PostgreSQL drill first creates two unprivileged roles on its private primary. It revokes insert from the first role, disallows new logins, and tests both the open connection and a fresh connection. Only the replacement can append the second row. The original session tries again after replacement.

Use the optional Garage argument on an isolated local instance with boto3 installed.

```bash
bash tests/lab/garage.sh --check-rotation python -m pytest -q tests/test_file_lifecycle.py -k shared_digest
```

This creates a third private bucket. Its first key writes generation one, retains read access and loses write access. A direct PUT must fail with HTTP 403 both before and after the second key writes generation two. The lab verifies the resulting object. Neither drill attempts to fence a privileged account, cancel an in-flight transaction, revoke an open POSIX handle or isolate independent hosts. A real capture needs separate verification of all direct writers, outstanding transactions, mounted clients and storage permissions.

## Revoca dei permessi di scrittura diretta

La prova PostgreSQL usa due ruoli privi di privilegi amministrativi. Verifica una sessione già aperta, rifiuta il nuovo accesso del vecchio ruolo e controlla la scrittura del secondo ruolo. L'opzione Garage sopra indicata crea un terzo bucket temporaneo. Alla prima chiave resta solo la lettura. I tentativi di modifica devono fallire con HTTP 403 sia prima sia dopo il subentro della seconda chiave. Il contenuto finale deve corrispondere alla seconda scrittura. La prova non copre transazioni già avviate, account privilegiati, descrittori POSIX aperti o host indipendenti.

## Virtual HA lab · Laboratorio HA virtuale

[CI workflow and local reproduction](virtual/README.md) for private Ethernet partitions, abrupt VM loss, QMP fencing and independent synthetic disk writes. [Local r328 measurements](virtual/RESULTS.md) include limits on physical qualification.

Il [collaudo in CI](virtual/README.md) interrompe la rete Ethernet privata, verifica la perdita di una VM e controlla le scritture dirette su disco sintetico. Le [misure locali r328](virtual/RESULTS.md) riportano i limiti della prova.
