# Recovery resume — r99

A recovery that failed while restoring S3 can be resumed by rerunning `packsphere-recovery-run` with `--resume` and the same destination and attested inputs. Staged files are checked against a local SHA-256 checkpoint bound to the original offline bundle. The checkpoint is created after successful staging and before remote S3 writes. If staged bytes change, the command refuses to resume. PostgreSQL is never reimported automatically. Do not interpret this as distributed fencing or online backup consistency.
