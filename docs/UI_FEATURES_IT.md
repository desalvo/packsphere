# Console operativa di PackSphere

[English](UI_FEATURES_EN.md)

Apri la pagina iniziale del server, accedi e scegli uno spazio di lavoro. Lo spazio selezionato e il token di sessione rimangono nella scheda del browser. **Esci** chiude la sessione locale. **Il mio profilo → Esci da tutti i dispositivi** revoca le sessioni sul server. Copia ogni nuova credenziale prima di chiudere la finestra. Fuori dai test locali isolati usa HTTPS.

Puoi cambiare lingua prima e dopo l'accesso. Il browser memorizza la scelta IT o EN. La console segue il tema del dispositivo e sugli schermi piccoli raggruppa le pagine nel **Menu**. Titoli, controlli, messaggi di stato, conferme, date, numeri ed errori seguono la lingua selezionata. Nomi dei protocolli, identificativi del server, report JSON originali, evidenze di audit ed esportazioni conservano i valori di origine. Le finestre native seguono la lingua del browser.

## Funzioni di GUI, API e CLI

Nella tabella `T` indica `/api/tenants/{slug}` e `A` indica `/api/admin`. L'ultima colonna elenca gli strumenti operativi correlati. Per le righe prive di CLI dedicata usa la console o le API autenticate.

| Pagina | Operazioni disponibili | Famiglie API | CLI o client correlato |
| --- | --- | --- | --- |
| Panoramica | Crea o seleziona uno spazio, verifica l'uso per categoria, le quote, le prenotazioni e i caricamenti recenti | `/api/tenants`, `T/usage`, `T/events`, `T/reservations/stats` | `packsphere-usage-reconcile` |
| File | Carica con avanzamento, filtra, scarica, controlla SHA-256, sostituisci, sposta nel cestino, ripristina, visualizza l'anteprima di conservazione o eliminazione, esplora i mirror condivisi | `T/artifacts`, `/files`, `T/trash`, `T/retention`, `T/mirrors` | `packsphere-reconcile` |
| Repository | Seleziona pacchetti DEB o RPM pubblici, indica progetto, formato, canale, distribuzione ed eventuale impronta GPG, pubblica, consulta e ripristina le generazioni | `T/publish`, `T/repositories/…/generations`, `…/rollback` | `packsphere-publication-recovery` |
| Registro OCI | Esplora repository, tag e manifesti, cambia visibilità, verifica integrità e sessioni di caricamento, rimuovi riferimenti, controlla e conferma la pulizia di blob o sessioni, accoda repliche configurate | `/api/oci/{slug}`, `A/oci-replicas` | Client del registro per invio e ricezione, `packsphere-oci-maintenance` |
| Membri e quote | Aggiungi membri, modifica i ruoli, rimuovi membri, cambia la quota, prenota spazio, conferma o annulla le prenotazioni, dismetti spazi vuoti | `T/members`, `T/quota`, `T/reservations`, `T/retire` | `packsphere-reservations` |
| Credenziali | Genera e revoca token CI con permessi specifici o token personali WebDAV e SFTP in sola lettura | `T/credentials`, `/api/me/dav-tokens` | Client WebDAV e SFTP |
| Contabilità | Stima i costi, simula un periodo UTC, salva, revisiona o annulla bozze, registra riferimenti a ricevute singole o in gruppo, controlla saldo, riconciliazione e registrazioni, esporta CSV e JSON | `/api/billing/plans`, `T/billing`, `T/ledger` | `packsphere-receipt-bundle` |
| Contabilità → Simulazione abbonamenti (amministratore) | Crea abbonamenti di prova a prezzo fisso, simula rinnovo, pagamento fallito, annullamento, rimborso ed esito della fattura, consulta eventi e riconciliazione | `A/sandbox/{slug}`, `…/subscriptions`, `…/simulate`, `…/invoice` | — |
| Il mio profilo | Cambia password, revoca le sessioni | `/api/me` | — |
| Utenti e limiti | Crea, disabilita, abilita o dismetti definitivamente utenti, revoca sessioni, modifica quote e limiti | `/api/users`, `A/users`, `A/settings/limits` | — |
| Stato e attività | Controlla disponibilità, disco, messaggi, avvisi e coda, riprova attività fallite o annulla quelle in coda, pulisci prenotazioni scadute | `/healthz`, `/readyz`, `A/metrics`, `A/jobs`, `A/reservations` | `packsphere-queue` |
| Mirror | Sostituisci definizioni JSON, accoda anteprime ed esecuzioni, segui l'avanzamento, scarica report autenticati e riprova attività fallite | `A/mirrors` | `packsphere-mirror`, `packsphere-mirror-audit` |
| Backup e ripristino | Verifica impostazioni e disponibilità, crea o accoda backup del database, controlla impronta e dimensione, scarica, elimina, applica la conservazione | `A/backups`, `A/jobs/backup` | `packsphere-backup-restore`, `packsphere-recovery-run`, `packsphere-post-restore-smoke` |
| Registro audit | Filtra, sfoglia, riepiloga ed esporta i record, verifica le operazioni incerte in base alle evidenze, configura la conservazione, controlla e conferma l'eliminazione | `A/audit` | `packsphere-audit` |

I lettori consultano i dati dello spazio. Gli editori e i gestori dispongono dei controlli di scrittura. I proprietari gestiscono anche membri e ciclo di vita dei file. Gli amministratori gestiscono il servizio, le quote degli spazi, la dismissione e le repliche. Il server convalida ogni richiesta. Aggiorna la pagina dopo un cambio di ruolo esterno o un conflitto su un file. Sostituzione ed eliminazione controllano l'impronta SHA-256 precedente. La console chiede conferma per le azioni distruttive. Controlla i conteggi in anteprima prima di confermare la pulizia.

La contabilità è una simulazione senza effetti fiscali. Non genera fatture o pagamenti. In **Contabilità → Simulazione abbonamenti**, scegli Starter (10 €) o Team (49 €) per lo spazio selezionato. Il pannello offre esclusivamente eventi di prova e non raccoglie dati dei clienti o di pagamento. Il menu cambia in base allo stato. Il rinnovo apre un altro ciclo con una fattura in attesa. Il rimborso restituisce l'importo simulato dell'ultimo periodo e chiude l'abbonamento. Scarica il **JSON non fiscale** dell'ultimo ciclo di ogni abbonamento di prova. Apri **Eventi simulati** per consultare lo storico e controlla la riconciliazione sopra la scelta del piano.

Per elaborare la coda servono i processi dedicati sul server. Usa **Aggiorna** per controllare l'avanzamento. La verifica del database riguarda il solo file di backup. Esegui il ripristino in un ambiente isolato, verifica separatamente l'archivio degli artefatti ed esegui le prove dopo il ripristino prima di riattivare il servizio.

## Prove nel browser

Dalla radice del progetto usa un ambiente isolato con Python 3.11 o successivo.

```sh
python -m pip install -e '.[dev]' playwright
python -m playwright install chromium --only-shell
python -m pytest -q tests/browser_dashboard.py tests/browser_mirror_report.py
```

Per usare un eseguibile Chromium esistente imposta `PACKSPHERE_TEST_CHROMIUM`. Per includere pubblicazione e ripristino APT installa `apt-utils` e imposta `PACKSPHERE_TEST_DEB` con il percorso di un DEB valido di prova. I test usano database SQLite temporanei, archivi locali, credenziali casuali e server HTTP sull'interfaccia di loopback. Verificano la console con risposte reali, i download autenticati, la persistenza della lingua, i ruoli, gli abbonamenti simulati e la navigazione mobile. Non contattano mirror di produzione, non trasferiscono immagini da registri remoti e non ripristinano database di produzione.
