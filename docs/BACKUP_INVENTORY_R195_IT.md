# Riconciliazione completa autenticata dei backup (r195)

Creare il catalogo autenticato direttamente dall’inventario con SHA-256 e limiti di lettura:

```sh
python -m packsphere.backup_inventory --root /secure/backups --sign-key-file /secure/catalog.key > /secure/catalog.json
python -m packsphere.backup_inventory --root /secure/backups --verify-catalog /secure/catalog.json --catalog-key-file /secure/catalog.key
```

La verifica rifiuta file aggiunti, mancanti, modificati, eccessivamente grandi o non regolari, nomi duplicati e autenticazione non valida. Salvare il catalogo fuori dalla directory esaminata. L’HMAC protegge l’integrità solo se la chiave resta segreta. Il controllo è in sola lettura e non crea snapshot coerenti tra sistemi diversi.

## Revisione r196 — scansione della directory tramite descrittore

L'inventario mantiene aperto un descrittore della directory, senza seguire link simbolici, per tutta la scansione; ogni archivio viene aperto relativamente a tale descrittore. Il file viene verificato prima e dopo la lettura, anche in modalita' di soli metadati. La modifica della directory o la sostituzione del percorso durante la scansione produce un errore, non un catalogo potenzialmente misto. Questa protezione in lettura non equivale a uno snapshot del filesystem: per acquisizioni DR coerenti occorre fermare le scritture o usare snapshot coordinati.
