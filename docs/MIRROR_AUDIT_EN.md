# Mirror fleet integrity audit

Release 0.1.0-r90. Use `packsphere-mirror-audit --root /var/lib/packsphere/mirrors --output /secure/mirror-audit.json` on a quiesced, local POSIX mirror store. The command is read-only and never attempts to repair or publish mirrors. Exit codes: 0 all consistent; 1 valid snapshots need state reconciliation; 2 invalid entries or tampering detected. The JSON report intentionally excludes file names, endpoints and credentials. Each mirror is checked against CURRENT, its SHA-256 inventory and persistent state; status is `ok`, `reconcile_required`, or `invalid`. Inspect and manually repair only under a maintenance window using `packsphere-mirror-reconcile`; independently inspect PostgreSQL queue history. A successful audit is not proof of storage fencing or distributed HA.


## r173 — CLI operativa audit amministrativo
La gestione audit dispone di una CLI autonoma (`python -m packsphere.audit_cli`) con `stats`, `list`, `export` e `prune`. Supporta filtri tenant, esito e date con fuso orario. I CSV sono creati in modo esclusivo con permessi privati; la retention usa anteprima salvo `--confirm`. Si completa il workflow applicativo di consultazione, esportazione e retention, non l’audit transazionale globale.
