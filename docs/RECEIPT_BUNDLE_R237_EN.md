# Receipt ledger portable archive (r237)

This completes the offline export and verification workflow for tenant-scoped **administrative, non-fiscal** receipt evidence. It does not verify bank settlement or issue fiscal invoices.

Export: `python -m packsphere.receipt_bundle_cli export /backup/receipts --tenant 1 --page-size 100 --hmac-key-file /secure/receipts.key`.

Offline verification: `python -m packsphere.receipt_bundle_cli verify /backup/receipts --hmac-key-file /secure/receipts.key --require-authentication`.

The destination directory must not yet exist. The bundle contains bounded JSON pages and a manifest with their digests and optional HMAC. Verification checks tenant isolation, pagination continuity, fixed watermark, record integrity, currency totals, extra members and unsafe links. Store a private (0600), >=32-byte HMAC key separately.

The closure covers offline evidence archival only, not live PostgreSQL fault testing or payment-provider integrations.
