# Upgrade and readiness

For an existing PostgreSQL r326 installation, stop writers, take a verified backup and apply migrations 0011 through 0013 in order. Review the migration plan with python scripts/migrate_postgres.py and use --apply only on the intended database with its backup available. Keep the application and workers at the same revision. Historical OCI uploads without uploader evidence cannot safely be assigned to an individual.

Use GET /healthz for process liveness and GET /readyz for admission. Readiness checks database access, the local data root, free space and the S3 bucket when configured. Allow HeadBucket on the configured bucket. A failed or delayed check returns 503. Check the database, mount and bucket before restarting workers. Readiness alone cannot certify failover.

# Accounting and recovery

Download accounting records bytes accepted by the ASGI server. A proxy or network failure can still prevent delivery to the client. A completed publication is tied to one generation. Resolve pending publication records against the active generation before retrying. Keep physical storage usage and logical billable quantities separate when checking deduplication.

Before enabling a deployment, reproduce the restore drill with isolated source and destination databases and buckets. Validate file and OCI downloads after restore. A single-machine exercise leaves physical writer fencing, independent host failure and site recovery to be verified.

## Package verification

GitHub Actions artifacts are test builds. CI generates a temporary key for repository checks. APT verifies the index and compares the downloaded DEB with the original build. The RPM test signs a private copy and runs DNF in an offline Rocky Linux 10.2 container. DNF checks both metadata and package signatures and resolves dependencies within the image. CI discards the key and excludes the signed copy from the artifacts. Before distribution, use operator-controlled keys and test service management and SELinux on a target host.
