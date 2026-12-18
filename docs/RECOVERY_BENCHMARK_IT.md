# Benchmark autenticato del recovery offline (r301)

Il benchmark ripristina un recovery set firmato in una nuova directory locale,
verifica il checkpoint e conferma che l’attivazione resti negata. Misura l’intera
prova locale con un orologio monotono. Non importa PostgreSQL, non scrive S3
remoto, non attiva segreti e non avvia servizi.

## Esecuzione e budget temporale

Riutilizzare la chiave HMAC privata del recovery set (32-4096 byte, permessi
0600). Non includerla nei report o nel controllo versione. La directory dei
report deve già esistere ed essere controllata dall’operatore; la destinazione
di staging e il nome del report devono essere nuovi. È disponibile anche il
comando installato `packsphere-recovery-benchmark`.

```bash
mkdir -p reports
python -m packsphere.recovery_benchmark run ATTESTAZIONE BUNDLE EXPORT_S3 ./prova-001 ./reports/prova-001.json --hmac-key-file ./hmac.key --budget-seconds 300
```

Aggiungere `--bucket-configuration CONFIG_BUCKET` se il set firmato include la
configurazione bucket. Sono richiesti input autenticati. Il report contiene UUID
univoco, inizio UTC, durata, budget ed esito, digest del bundle e conteggi
inventario. Non serializza credenziali sorgenti o byte della chiave. I report
sono privati, sincronizzati su disco, pubblicati atomicamente senza sovrascrivere
e autenticati HMAC-SHA256. Una prova fallita non produce report di successo;
lo staging può restare per ispezione. Un errore di durabilità successivo alla
pubblicazione può lasciare un report: verificarlo prima di decidere se conservarlo.

## Verifica e storico

```bash
python -m packsphere.recovery_benchmark verify ./reports/prova-001.json --hmac-key-file ./hmac.key
python -m packsphere.recovery_benchmark history ./reports/prova-001.json ./reports/prova-002.json --hmac-key-file ./hmac.key --expected-bundle-sha256 SHA256_BUNDLE
```

Lo storico autentica tutti i report con una sola chiave, rifiuta UUID duplicati
e bundle differenti, riporta durata minima/mediana/massima, ultima prova e numero
di superamenti dei rispettivi budget. L’ordine degli argomenti non determina la
prova più recente. Nessuna scansione ricorsiva; selezionare esplicitamente i file.
Limiti: 1000 prove, 1 MiB per report. Rifiutati link simbolici/hardlink, file
modificati, conteggi malformati, chiavi JSON duplicate e numeri non finiti.
Percorsi e directory superiori devono essere locali e controllati dall’operatore.

Codici di uscita: **0** = valido e nei limiti; **1** = valido ma fuori budget
(per lo storico: almeno una prova fuori dal proprio budget); **2** = errore di
validazione/esecuzione. Output JSON per CI. Il budget viene valutato dopo la
prova: non interrompe l’esecuzione come un timeout. Lo storico include solo le
prove riuscite; conservare separatamente i log dei tentativi falliti.

## Portata e gate residui

È una durata di prova offline, non RTO/RPO di produzione. Lo stesso digest non
implica hardware o carico uguali: controllarli nel confronto. HMAC dimostra il
possesso di una chiave condivisa, non una certificazione indipendente. Restano
aperti ripristino PostgreSQL/S3 reale, freeze dei writer esterni, fault injection
e HA multinodo. I report v1 restano verificabili con `recovery_drill verify-report`,
ma non vengono accettati come benchmark autenticati.
