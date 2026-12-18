# Complete authenticated backup inventory reconciliation (r195)

Create a signed catalog directly from a bounded SHA-256 inventory:

```sh
python -m packsphere.backup_inventory --root /secure/backups --sign-key-file /secure/catalog.key > /secure/catalog.json
python -m packsphere.backup_inventory --root /secure/backups --verify-catalog /secure/catalog.json --catalog-key-file /secure/catalog.key
```

Verification rejects added, missing, modified, oversized, or nonregular backup files, duplicate catalog names and invalid authentication. The catalog must be stored separately from the scanned backup directory. HMAC provides integrity only while the secret remains protected. This read-only validation does not provide a coherent multi-store snapshot.

## Revision r196 — pinned directory scanning

The inventory holds an open, non-symlink directory descriptor throughout the scan and opens each archive relative to that descriptor with no symlink following. The file descriptor is validated before and after reading even in metadata-only mode. Directory metadata changes and replacement of the named directory are treated as errors rather than producing a potentially mixed catalog. This is a read-side safety measure, not a filesystem snapshot: stop writers or use a coordinated snapshot for a DR-consistent capture.
