# Managed hourly storage observation (r325)

The service records one UTC-hour observation of logical generic artifact bytes
plus committed POSIX OCI blobs, including nested repositories. This is an hourly
approximation, not an exact time-weighted byte-hour integral, physical S3
reconciliation or proof of payment.

## Operation

Initialize the schema using the API installation. Configure the same database and
storage root; the worker never creates or migrates schema. Preview without writes:
`packsphere-storage-metering --dry-run --limit 1000`.
Run once: `packsphere-storage-metering-worker --once`.

A run pins a database-authoritative UTC hour and maximum tenant ID, processes
bounded pages, and commits each tenant's ledger/outbox pair together. A crash can
leave earlier tenants committed; retry validates their original observations and
continues without double counting. Missing/corrupted outbox pairs fail closed.
New tenants beyond the pinned ID watermark are observed on the next run. The
PostgreSQL tenant admission lock precedes inventory reads; live concurrency is not
certified. SQLite provides local development behavior only.

## Optional deployments

- Compose: `docker compose --profile metering up -d storage-metering`, or the
  equivalent Podman Compose command. The storage mount is read-only.
- Kubernetes: customize `deploy/storage-metering-cronjob.yaml`, including namespace,
  `packsphere-env` Secret, `packsphere-data` PVC and image. It ships suspended.
  Enable explicitly after checking the accounting policy and scheduling/storage
  constraints. Runs every five minutes with Forbid concurrency and a start deadline.
- Native Linux: `packaging/packsphere-storage-metering.service` is included by the
  DEB/RPM builder. Requires the packsphere user/group, protected environment file
  `/etc/packsphere/packsphere.env` and installed virtualenv `/opt/packsphere/venv`.
  The unit is not automatically enabled. It uses read-only filesystem protection.

Configure `PACKSPHERE_RECOVERY_WRITER_FENCING_RESOURCE` explicitly in the worker's
container environment or native environment file when coordinated capture is used.
It must match every participating writer and requires PostgreSQL. It is cooperative
and does not stop external storage/database writers.

The loop polls every 300 seconds; existing hourly observations are validated and
preserved. It never invents missed historical hours. Shutdown drains the current
pass and interrupts the wait. Continuous mode logs and retries failures; one-shot
mode returns non-zero on failure. An absent root or direct symlink root is rejected.

## Historical labels and limitations

Before r325 the CLI labeled current usage as the previous hour by default. It now
uses the current hour. Python `sample_hour` preserves historical approximation
compatibility; the CLI requires both `--hour ISO_TIMESTAMP` and
`--allow-historical-approximation`. This labels current data deliberately; it does
not reconstruct historical usage. Historical CLI pages expose `next_after_tenant`;
continue explicitly with `--after-tenant ID`. Managed runs page automatically.
Check JSON/log counters `recorded`, `already_recorded`, `scanned`, `pages` and the
observation timestamp. No success is reported for a corrupted ledger/outbox replay.

B11 remains open for exact temporal integration and live PostgreSQL/S3/deployment
validation. No real deployment or server was modified by development.
