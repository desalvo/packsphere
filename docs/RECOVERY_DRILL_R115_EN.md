# Recovery rehearsal (r115)

Run from the project root:

```sh
python -m packsphere.recovery_drill ATTESTATION BUNDLE S3_EXPORT /safe/new-drill-directory --bucket-configuration BUCKET_CONFIG
```

Omit `--bucket-configuration` for recovery sets without the optional metadata.
The command first verifies the attested inputs, stages the offline DB/POSIX archive
into a **new directory**, verifies the durable staging checkpoint and inventory,
and executes the read-only readiness gate. It prints a JSON report, leaves the
staged directory available for inspection, and exits nonzero if any check fails.
No database import, S3 writes, secret activation or service restart occurs.
This is **not an online-consistent backup, remote failover certification, or
proof that writers on shared storage have been fenced**. Retain quarantine
until the external dependencies have been verified by an operator.
