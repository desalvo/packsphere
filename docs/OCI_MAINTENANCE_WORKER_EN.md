# Automated OCI upload maintenance (POSIX)

The `packsphere-oci-maintenance` executable independently removes expired `.part` upload sessions from all visible tenants and repositories. It is **not** an S3 implementation and does not remove published images, manifests or tag pointers. It must mount the same shared POSIX volume as the OCI application.

Run `packsphere-oci-maintenance --once --dry-run` to inspect only, or `packsphere-oci-maintenance --once` to remove sessions that are older than 24 hours. `--limit 10000` bounds the number of examined upload files per run. Use `--age-hours 48` to increase the minimum age. With no `--once`, the process repeats every 24 hours by default.

The worker ignores symbolic links, unexpected repository identifiers and invalid session IDs. Before deletion it takes an exclusive nonblocking session lock and rechecks mtime and inode. A current uploader holding the lock is skipped. Summary JSON is logged, including eligible, deleted, reclaimed bytes, busy files and errors. Repeated invocations are safe.

In Docker Compose, the `oci-maintenance` service runs separately. In Kubernetes, apply `deploy/oci-maintenance-cronjob.yaml` **only after** checking the PVC name, image version, mount path, and storage mode. The CronJob uses `concurrencyPolicy: Forbid`; separate deployments should not use overlapping writers without shared POSIX locks. For S3, disable this worker until an S3-native distributed cleanup path is available.
