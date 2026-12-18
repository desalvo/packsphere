# Coordinated capture r121 — freeze generation and concurrency

The offline capture coordinator supports `expected_freeze_token` in addition to the existing boolean freeze assertion. When supplied, every freeze verification must return the **same exact type and token**; changing a generation (including a lease being replaced during the backup) aborts certification and removes the recovery-set attestation. A `True` boolean cannot substitute for numeric token `1`. Without an expected token, legacy strict-boolean assertions remain supported, but do not protect against renewal of a lost freeze.

The destination parent also holds a non-blocking advisory `.packsphere-capture.lock` for the duration of capture. It rejects concurrent cooperating captures on one host and refuses symlink lock files. Its scope is local and it does **not** replace an independently enforced distributed writer freeze, storage snapshot, or CephFS/NFS fencing. The operator must enforce the freeze externally and supply a generation-stable check; this is not an online no-pause backup.

The attested artifacts remain for manual investigation on failure, except for the invalid attestation, which is removed and synced. A recovery set must be verified before use. Do not reactivate writer processes automatically after partial recovery.
