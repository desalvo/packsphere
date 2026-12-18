# Manutenzione automatica degli upload OCI (POSIX)

L'eseguibile `packsphere-oci-maintenance` elimina autonomamente le sessioni `.part` scadute da tutti i tenant e repository visibili. **Non** supporta S3 nativo e non elimina immagini, manifest o tag già pubblicati. Deve montare lo stesso volume POSIX dell'applicazione OCI.

Usare `packsphere-oci-maintenance --once --dry-run` per simulare oppure `packsphere-oci-maintenance --once` per eliminare le sessioni inattive da oltre 24 ore. `--limit 10000` limita il numero di file esaminati a ogni esecuzione. `--age-hours 48` aumenta l'età minima. Senza `--once` il processo ripete il controllo ogni 24 ore.

Il worker ignora link simbolici, identificativi non validi e repository inattesi. Prima della cancellazione acquisisce un lock esclusivo non bloccante e verifica nuovamente data e inode. Le sessioni attive bloccate da altri processi vengono saltate. Il resoconto JSON registra sessioni eleggibili, cancellate, spazio recuperato, lock occupati ed errori. È sicuro rieseguire la pulizia.

In Docker Compose è presente il servizio separato `oci-maintenance`. In Kubernetes verificare nome del PVC, immagine, mount e modalità storage prima di applicare `deploy/oci-maintenance-cronjob.yaml`. Il CronJob usa `concurrencyPolicy: Forbid`. Per backend S3 disattivare questo worker fino alla disponibilità di un cleanup distribuito nativo.
