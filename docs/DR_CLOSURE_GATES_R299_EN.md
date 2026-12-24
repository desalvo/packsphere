# Disaster recovery acceptance criteria

An advisory lock protects participating writers. Direct storage and database clients must also be stopped or fenced.

1. Stop schedulers, running jobs, privileged writers and direct PostgreSQL, POSIX and S3 access.
2. Independently confirm the freeze and its monotonically increasing generation throughout capture.
3. Require PostgreSQL locking, local inventory, bucket configuration and a protected HMAC key.
4. Check the attestation, bundle, S3 export and configuration before restoring.
5. Restore into an isolated environment. Verify integrity and application behavior before admitting writers.
6. Demonstrate exclusion of cooperative and external writers in a live drill.
7. Inject failures and measure RPO and RTO against explicit objectives across all three storage systems.

Keep acceptance open until every requirement has evidence.
