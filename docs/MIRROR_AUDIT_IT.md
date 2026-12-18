# Verifica di integrità di tutti i mirror

Release 0.1.0-r90. Eseguire `packsphere-mirror-audit --root /var/lib/packsphere/mirrors --output /secure/mirror-audit.json` su storage POSIX locale, preferibilmente con writer fermi. Il comando è in sola lettura e non ripara o pubblica alcun mirror. Codici di uscita: 0 tutto coerente; 1 snapshot valido da riconciliare con lo stato; 2 voci non valide o manomesse. Il report JSON esclude volutamente nomi dei file, URL e credenziali. Sono verificati CURRENT, inventario SHA-256 e stato persistente per ogni mirror; stati `ok`, `reconcile_required` e `invalid`. Procedere alle riparazioni con `packsphere-mirror-reconcile` soltanto in manutenzione; verificare separatamente lo storico PostgreSQL. La verifica non certifica fencing fisico o HA distribuita.


## r173 — CLI operativa audit amministrativo
La gestione audit dispone di una CLI autonoma (`python -m packsphere.audit_cli`) con `stats`, `list`, `export` e `prune`. Supporta filtri tenant, esito e date con fuso orario. I CSV sono creati in modo esclusivo con permessi privati; la retention usa anteprima salvo `--confirm`. Si completa il workflow applicativo di consultazione, esportazione e retention, non l’audit transazionale globale.
