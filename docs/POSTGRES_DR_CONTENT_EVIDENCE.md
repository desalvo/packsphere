# PostgreSQL DR content evidence (r245)

On an isolated, quiesced source database, generate HMAC-authenticated evidence. On a separately restored PostgreSQL database verify the same logical rows. The CLI never performs imports or switches services.

```sh
python -m packsphere.recovery_pg_evidence capture postgresql://user@host/source ./pg-evidence.json --hmac-key-file ./secret.key
python -m packsphere.recovery_pg_evidence verify postgresql://user@host/restore ./pg-evidence.json --hmac-key-file ./secret.key
```

Use a private HMAC file (at least 32 bytes) and protect evidence output as sensitive. The snapshot streams rows while PostgreSQL sorts canonical row JSON in a repeatable-read read-only transaction. Only four core tables are currently included: tenants, users, artifacts, ledger_events. Other tables and externally stored blobs are **not** covered. Database usernames/passwords embedded in URLs can be visible in process listings; prefer PostgreSQL password files and restricted local execution.

A matching result is independent read-only evidence for the selected database tables, not a proof of the time-consistency of the source snapshot with POSIX and S3, nor HA fencing. Do not activate production solely on the strength of this report.

## Full application schema coverage (r246)

Use `capture ... --all-tables` to include every ordinary table discovered in PostgreSQL `public` (maximum 512). The signed v2 evidence authenticates the entire table inventory, row counts and per-table SHA-256. Verification discovers the destination inventory independently, rejecting extra and missing tables and content mismatches. The legacy v1 four-table evidence remains accepted for backwards compatibility and is **not** full-schema coverage. Run only against an isolated source and restored destination; a logical match does not establish POSIX/S3 snapshot consistency, nor compare database sequences, extensions, other schemas, physical blobs or external secrets.
