# Recupero mirror dopo un'interruzione della pubblicazione

`packsphere-mirror-reconcile --root /var/lib/packsphere/mirrors --mirror example` verifica senza modifiche il puntatore `CURRENT`, l'inventario SHA-256 e `state.json`. Il codice di uscita 2 indica una divergenza dello stato.

Arrestare **tutti** i processi di mirroring su tutti i nodi ed esaminare lo storico dei job PostgreSQL prima di procedere. Dopo aver confermato l'arresto, eseguire `packsphere-mirror-reconcile --root /var/lib/packsphere/mirrors --mirror example --reconcile-state --writers-stopped` per ricostruire solo `state.json` dopo la verifica dei digest. Il record riporta `status=reconciled` e `requires_queue_review=true`: **non** dimostra che la transazione del job sul database sia stata confermata. Non modifica mai `CURRENT`, inventari o artefatti. Verificare la coerenza del repository e lo storico prima di riabilitare le scritture.

Non si tratta di fencing fisico, riparazione online o certificazione di failover distribuito. Se lo snapshot `CURRENT` non è valido, rifiutare la riconciliazione e ripristinare da un backup verificato.

## r107 — Intent persistente di pubblicazione
Prima di cambiare CURRENT viene registrato `.publication-intent.json`. Se il processo si arresta dopo lo swap o prima della conferma del lease e della scrittura di state.json, le successive pubblicazioni vengono bloccate. Arrestare **tutti** i writer, controllare inventari SHA-256 e storico dei job, poi usare la riconciliazione offline con `--writers-stopped`. Nessun meccanismo qui può revocare una scrittura di un client CephFS/NFS fisicamente isolato.
