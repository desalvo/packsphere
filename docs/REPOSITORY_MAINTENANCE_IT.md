# Manutenzione repository (0.1.0-r16)

PackSphere verifica i nomi dei pacchetti, blocca i duplicati e i sorgenti symlink e genera indici APT per amd64 e arm64 quando sono disponibili pacchetti corrispondenti. I pacchetti DEB indipendenti dall'architettura sono inclusi in ciascun indice. Sono necessari `dpkg-deb` e `apt-ftparchive` nell'immagine del publisher.

`verify_generation(base, generation)` verifica i checksum SHA256 degli snapshot immutabili. `prune_generations(base, keep=3, dry_run=True)` mostra un'anteprima della retention e preserva sempre CURRENT. Utilizzare soltanto uno storage con lock POSIX affidabili e writer coordinati; S3 e lock distribuiti sono ancora da realizzare. La pulizia può eliminare la cronologia del rollback: eseguire prima verifiche e backup.

Questa revisione **non** certifica firme digitali, installazioni con APT/DNF né atomicità multi-nodo. È una versione preliminare.
