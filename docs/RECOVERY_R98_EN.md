# Coordinated offline PostgreSQL import

Run `packsphere-recovery-run attest.json recovery.tar s3-export recovery-new --postgres-source postgresql://source/db --postgres-destination postgresql://target/emptydb` for a verified bundle and a separate empty database. Supply optional `--bucket` and `--endpoint-url` for S3. Quiesce writers; a failed S3 transfer after importing PostgreSQL requires explicit operator recovery. Secrets are never applied. No online consistency, HA or physical fencing is implied.
