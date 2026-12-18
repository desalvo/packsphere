# PackSphere r236 — archiviazione audit multi-file

Per esportare una cronologia audit senza il precedente limite di 8 MiB per l'intero archivio:

```sh
python -m packsphere.audit_cli export-bundle /backup/audit-tenant-1 --tenant 1 --page-size 500 --hmac-key-file /secure/audit.key
python -m packsphere.audit_cli verify-bundle /backup/audit-tenant-1 --hmac-key-file /secure/audit.key --require-authentication
```

La directory di destinazione non deve esistere. Le pagine sono limitate individualmente a 8 MiB: ridurre `--page-size` se necessario. Il verificatore controlla HMAC del manifest e delle pagine, digest, ordine, cursori, conteggi, tenant e membri estranei. Archiviare la directory **completa**; il formato non certifica che ogni API abbia emesso il relativo evento audit. L'esportazione deve essere eseguita con accesso al database e un'adeguata retention; gli eventi già eliminati non possono essere recuperati. Per dataset estremamente grandi è previsto un limite di sicurezza di 100000 pagine.
