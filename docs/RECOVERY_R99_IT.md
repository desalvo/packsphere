# Ripresa del disaster recovery — r99

Dopo un errore durante il restore S3, ripetere `packsphere-recovery-run` con `--resume`, stessa destinazione e stessi backup attestati. Tutti i file locali vengono ricontrollati rispetto a un checkpoint SHA-256 legato al bundle originale. Il checkpoint viene creato prima delle scritture S3. Il comando rifiuta file alterati e non ripete automaticamente l’importazione PostgreSQL. Non equivale a fencing distribuito o snapshot online atomico.
