# Guided offline recovery staging (r97)

`packsphere-recovery-run` verifies the recovery-set attestation (DB/POSIX and S3 export) before touching either destination. An optional S3 destination is preflighted first; an empty destination may be populated, and a partial destination requires `--resume`. Objects are conditionally created and verified by re-reading. The local destination must **not exist**. In case of remote failure, prepared local files are deliberately retained for inspection.

```
packsphere-recovery-run recovery-set.json recovery.tar /secure/s3-export /new/local/restore --bucket new-recovery-bucket --endpoint-url https://rgw.example
```

The command is **not** a transactional recovery of all components: PostgreSQL import, Secret activation, configuration activation and actual service cutover remain manual. A failed S3 phase can leave a partial recovery, which must be verified before restarting with a new local destination and `--resume`. Require all application writers stopped throughout recovery. This tool does not supply physical fencing, live snapshots or a zero-downtime failover.
