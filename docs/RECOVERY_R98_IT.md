# Importazione PostgreSQL nel recovery offline coordinato

`packsphere-recovery-run` accetta `--postgres-source` e `--postgres-destination` insieme per importare il dump verificato in un database PostgreSQL diverso e vuoto, con verifica preventiva del set di recovery. Le scritture devono essere fermate. Un errore S3 dopo l’importazione richiede intervento amministrativo. I Secret non vengono attivati. Non garantisce atomicità online né fencing fisico.
