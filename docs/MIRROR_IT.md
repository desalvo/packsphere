# Mirroring schedulato di repository remoti

`packsphere-mirror` è un servizio indipendente che replica file remoti in snapshot immutabili su storage POSIX. Sono disponibili HTTP/HTTPS con manifest `mirror-index.json`, WebDAV/WebDAVS (PROPFIND), FTP/FTPS con MLSD, S3 compatibile (anche Ceph RGW), rsync e SCP. Si tratta di **mirroring di file**: non firma nuovamente repository APT/RPM, non importa automaticamente immagini nel registry OCI e non garantisce snapshot atomici del server sorgente.

Impostare `/etc/packsphere/mirrors.json` usando il formato di `docs/MIRROR_EN.md`, custodire credenziali in file separati con permessi `0600` e non inserirle negli URL. Per S3 si usano le credenziali del client boto3, preferibilmente tramite IAM. Per rsync/SCP configurare autenticazione SSH senza interazione e verifica della chiave host; installare i relativi binari. FTPS verifica il certificato del server e cifra il canale dati. FTP in chiaro è disponibile solo per mirror pubblici anonimi. Per i download autenticati usare FTPS o HTTPS. I token bearer richiedono HTTPS e un URL di download diretto senza reindirizzamenti. I reindirizzamenti HTTP pubblici devono restare nello stesso repository e sulla stessa origine.

Simulazione: `packsphere-mirror --config /etc/packsphere/mirrors.json --root /var/lib/packsphere/mirrors --once --dry-run`. Per eseguire rimuovere `--dry-run`; `--mirror NOME` limita l'esecuzione a una sorgente. Senza `--once`, il worker controlla periodicamente gli intervalli, con una granularità di un minuto.

Ogni esecuzione scarica uno snapshot completo in staging, valida i percorsi, controlla gli SHA-256 disponibili e aggiorna atomicamente il file `CURRENT` verso la nuova directory `snapshot-...`. Gli snapshot precedenti rimangono per consentire rollback; la retention automatica non è ancora presente. Sorvegliare lo spazio disponibile.

Gli snapshot **non diventano automaticamente** repository tenant pubblicati: l'integrazione con l'interfaccia amministrativa e la pubblicazione attraverso gli adattatori APT/RPM/OCI sono ancora da completare. La schedulazione multi-pod con fencing e la gestione delle credenziali da interfaccia richiedono ulteriori sviluppi. Solo amministratori fidati devono poter modificare le sorgenti perché gli URL remoti possono raggiungere servizi interni; applicare policy di egress.

### Pianificazione persistente, snapshot e stato (r73)

Ogni sincronizzazione riuscita registra `state.json` nella directory privata del mirror. Un'operazione interrotta o fallita non aggiorna `last_success`: dopo un riavvio lo scheduler non considera completato il lavoro fallito. Per consultare lo stato senza collegarsi alla sorgente: `packsphere-mirror --config /etc/packsphere/mirrors.json --root /var/lib/packsphere/mirrors --status`.

Il parametro `retain_snapshots` (intero da 1 a 1000; default **3**) elimina gli snapshot completati più vecchi dopo la nuova pubblicazione, preservando sempre CURRENT. La modalità `--dry-run` non pubblica CURRENT e non aggiorna lo stato persistente. La pulizia di staging interrotti e il coordinamento tra più nodi restano attività distinte.

Esempio: `{"name":"vendor","protocol":"https","url":"https://example.org/repository/","interval_seconds":3600,"retain_snapshots":3}`.

## Integrazione nella dashboard amministrativa (r74)

Gli amministratori possono consultare i mirror configurati e lo stato persistente, sostituire le definizioni dall'editor JSON ed eseguire manualmente una simulazione oppure una sincronizzazione dalla sezione Amministrazione > Mirror dei repository. Le API riservate agli admin sono `GET /api/admin/mirrors`, `PUT /api/admin/mirrors` e `POST /api/admin/mirrors/{name}/run?dry_run=true|false`. Le definizioni sono salvate con permessi 0600 nella root POSIX dello storage (`mirrors/admin-mirrors.json`). Per attivare la schedulazione, puntare esplicitamente il worker `packsphere-mirror --config` a quel file e montare la stessa root; il worker standalone non eredita automaticamente la configurazione web. Non inserire segreti direttamente nel JSON: usare file credenziali protetti. L'esecuzione HTTP resta un'operazione lunga non ancora registrata nella coda globale.

## Job asincroni di amministrazione (r75)

I pulsanti amministrativi **Esegui** e **Anteprima** accodano un job `mirror` nella coda PostgreSQL/SQLAlchemy e restituiscono HTTP 202 con un identificativo, senza mantenere aperta la richiesta web. Avviare `packsphere-queue` come processo separato: il worker legge le definizioni amministrative da `<storage_root>/mirrors/admin-mirrors.json` ed esegue il mirroring con pubblicazione atomica. Gli amministratori possono esaminare stato, tentativi ed errori sintetici nello **Storico job mirror** oppure con `GET /api/admin/mirrors/jobs?limit=20`. `POST /api/admin/mirrors/jobs/{id}/retry` accoda una **nuova** esecuzione solo per job falliti. I job abbandonati vengono recuperati dai lease della Global Queue e i lock POSIX proteggono le pubblicazioni. Non sono ancora disponibili progressi per singolo file, download dei log o uno storico completo oltre i 500 job candidati più recenti. Più istanze devono condividere storage e database.

## r76 — Mirror job diagnostics

Authorized administrators may query `GET /api/admin/mirrors/jobs/{id}/report` for file and transferred-byte counts, stage and final status. No credential or source URL is recorded in the progress report. Reports are written under `<storage_root>/mirrors/.job-reports` and require a shared, protected PVC when using multiple worker pods. Logs remain accessible through standard worker logs; downloadable full diagnostic archives and cross-pod publication fencing are not yet certified.

### r79 accesso tenant autenticato agli snapshot
Impostare `tenant_slug` nella definizione amministrativa del mirror per associare lo snapshot immutabile CURRENT al tenant. Gli utenti del tenant e gli amministratori globali possono elencare `GET /api/tenants/{slug}/mirrors`, consultare l'inventario SHA-256 con `GET /api/tenants/{slug}/mirrors/{mirror_name}/files` e scaricare i file in sola lettura con autenticazione da `GET /api/tenants/{slug}/mirrors/{mirror_name}/download/{file_path}`. Prima della lettura viene verificato l'intero inventario, con costo maggiore rispetto al normale serving statico. Questo non abilita automaticamente repository pubblici APT/RPM o un registry OCI. Il worker rinnova il lease prima della pubblicazione, ma il fencing distribuito completo richiede ulteriori verifiche.

## Mirroring HTTP incrementale verificato (r82)
Un file invariato con SHA-256 pubblicato dalla sorgente viene copiato da uno snapshot locale già integralmente verificato anziché riscaricato. Anche i file riutilizzati sono riverificati durante la copia; quelli privi di hash vengono sempre scaricati. Il limite dei download riguarda i byte remoti, ma occorre spazio locale sufficiente. Il lease viene verificato di nuovo appena prima della pubblicazione.


r88: le pubblicazioni rifiutate eliminano soltanto gli snapshot nuovi e non pubblicati; gli snapshot già pubblicati restano disponibili per il recupero.

### r108: serializzazione transazionale delle pubblicazioni

Con PostgreSQL la pubblicazione acquisisce un `pg_advisory_xact_lock`
specifico per mirror **prima** della verifica del lease del job. Anche job
differenti che pubblicano lo stesso mirror non possono quindi entrare
contemporaneamente nella sezione critica protetta dal database. Il lock viene
rilasciato alla conclusione della transazione o alla perdita della connessione;
restano obbligatori l'intento persistente e la riconciliazione offline per
scritture dall'esito incerto. Questo è un meccanismo di serializzazione
cooperativa, **non fencing fisico** di un writer CephFS/NFS isolato. I test
unitari non certificano il comportamento multinodo in condizioni di split-brain.

## r109: protezione contro generazioni obsolete

Prima di sostituire CURRENT, il publisher ricontrolla la generazione esatta di
CURRENT e state.json **all'interno** del lock PostgreSQL per mirror. In caso di
pubblicazione concorrente o di nuovo intento persistente, l'operazione viene
interrotta senza sovrascrivere CURRENT. Gli intenti incerti richiedono una
riconciliazione offline. Questo protegge i writer PostgreSQL cooperativi, ma
non realizza il fencing fisico dei client filesystem isolati.
