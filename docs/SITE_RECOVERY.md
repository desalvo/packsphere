# Isolated site recovery / Ripristino di un sito isolato

[CI `049eb45`](https://github.com/desalvo/packsphere/actions/runs/51596932319) · Both cold recoveries passed on one host. Restored 2/2 and 4/4 acknowledged objects in 2.6261 s and 2.3848 s, with no writes lost under quiescence. Strict verification accepted all five DR rows. Lab objectives only. [Reports and scope · Rapporti e limiti](validation/r328/RESULTS.md)

## Run the drill / Esecuzione

Use an unprivileged user on a disposable Linux x86-64 runner with PostgreSQL 16 binaries and Garage 2.1.0 on PATH. The CI workflow pins the Garage binary by SHA-256. Use a new output directory.

Usare un utente senza privilegi su un runner Linux x86-64 temporaneo con PostgreSQL 16 e Garage 2.1.0 nel PATH. La CI verifica il binario Garage con SHA-256. Scegliere una directory di uscita nuova.

```sh
python -m pip install -e '.[dev,s3]'
export PATH="/usr/lib/postgresql/16/bin:$PATH"
python tests/lab/site_recovery.py --run --output dr-evidence
python -m packsphere.production_gates dr-evidence/dr-evidence.json --report-dir dr-evidence --strict
```

The drill must exit 0. The last command deliberately exits 1 with only the disaster recovery domain ready. Check the report digest and Actions run before admitting any evidence. The two JSON files are unsigned lab evidence. The authenticated backups, credentials and keys stay in a private temporary directory and are removed after the run.

La prova deve uscire con codice 0. L’ultimo comando restituisce 1 perché soltanto il dominio disaster recovery dispone delle prove richieste. Verificare il digest del rapporto e l’esecuzione Actions prima di accettare le prove. I due JSON documentano il laboratorio e sono privi di firma. Backup autenticati, credenziali e chiavi restano in una directory temporanea privata rimossa a fine prova.

## Scope

1. The application stores a file in Garage and an OCI blob on POSIX. Revoke the publisher, stop an open POSIX writer, deny SQL inserts and new logins, and deny direct S3 writes. Check the freeze generation and contention on the PostgreSQL writer lock.
2. With writers stopped, dump PostgreSQL. Inventory local files and export S3. Verify the HMAC-bound set before publishing and reject a wrong key. Stop PostgreSQL immediately, kill Garage and move the retired tree offline.
3. On fresh services, restore the dump, files, configuration and encrypted secrets. Rotate service keys, verify the retired credentials are refused and compare all accepted sample objects byte for byte. Commit and reread new objects. Repeat from the alternate site to a rebuilt primary using the newer snapshot.
4. Each leg must lose zero acknowledged sample objects and take at most 180 seconds from simulated loss through successful new reads and writes. Capture time is recorded separately. The workload is quiesced before loss. All processes, the witness and the vault share one host. The timings apply to this fixture only.

The Garage profile checks native ACLs, quota and disabled website exposure. It does not exercise AWS bucket controls or certify the AWS-specific strict fencing profile. An independent site, offsite backups and production recovery times require separate operational validation.

## Perimetro

1. L’applicazione salva un file su Garage e un blob OCI su POSIX. La prova revoca il token di pubblicazione, ferma un processo con file aperto, impedisce inserimenti SQL e nuovi accessi e nega le scritture S3 dirette. Controlla la generazione del blocco e la contesa sul lock PostgreSQL.
2. A scritture ferme esegue il dump PostgreSQL, inventaria i file locali ed esporta S3. Verifica l’insieme autenticato con HMAC prima di pubblicarlo e rifiuta una chiave errata. Arresta immediatamente PostgreSQL, termina Garage e sposta la directory del sito fuori servizio.
3. Su servizi nuovi ripristina dump, file, configurazione e segreti cifrati. Ruota le chiavi, verifica il rifiuto delle vecchie credenziali, confronta ogni oggetto campione byte per byte e prova nuove scritture e letture. Ripete il percorso dal sito alternativo al primario ricostruito con la copia più recente.
4. Per ciascun passaggio sono ammesse zero perdite di oggetti campione confermati e al massimo 180 secondi dalla perdita simulata alla verifica delle nuove scritture e letture. Il tempo di acquisizione è separato. Le scritture sono sospese prima del guasto. Servizi, registro della generazione e copie condividono un host. I tempi valgono per questo carico di prova.

Il profilo Garage controlla permessi nativi, quota e accesso web disattivato. Restano fuori dal test i controlli bucket e il profilo di fencing rigoroso specifici di AWS. Sito indipendente, copie fuori sede e tempi di ripristino in produzione richiedono una verifica operativa separata.
