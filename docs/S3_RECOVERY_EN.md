# S3/Ceph RGW tenant blob recovery (offline)

Run while **all writers are quiesced**. This CLI exports only the `tenants/<id>/blobs/sha256/` object namespace to a new local directory, with digest and size verification. The database, OCI blobs in separate namespaces, configuration and Secrets must be backed up separately.

```sh
packsphere-s3-recovery export MYBUCKET /secure/s3-export --endpoint-url https://rgw.example
packsphere-s3-recovery verify /secure/s3-export
```

Export never deletes or mutates source objects. Restore to a destination bucket is available with `packsphere-s3-recovery restore TARGETBUCKET /secure/s3-export --endpoint-url https://rgw-target.example`: it requires all destination keys to be absent and checks each uploaded object by read-back. An interrupted restore can leave a partial destination; review before retrying. Complete installation recovery is **not implemented**. Treat a failed or interrupted export directory as incomplete; choose a fresh destination. A live listing is not a consistent snapshot without stopped writes or bucket snapshot isolation.

## Safe resume and target verification (r92)

Restoration uses conditional S3 PutObject (`If-None-Match: *`) to prevent overwriting an object created concurrently. After interruption, `restore --resume` verifies existing objects byte-for-byte and uploads only missing objects. `verify-target` checks the destination without writing. Source database and writers must remain quiesced during coordinated recovery. Object stores must support conditional writes; otherwise restore fails rather than silently falling back.

## Coordinated recovery preflight (r96)

After creating an offline recovery-set attestation and before restoring to a new
bucket, inspect the destination without writing:

```sh
packsphere-recovery-set preflight recovery-set.json recovery.tar /secure/s3-export \
  destination-bucket --endpoint-url https://rgw.example --strict
```

The tool verifies the full attested DB/POSIX archive and S3 export first, then
checks the destination objects. The JSON report recommends `restore` when empty,
`resume` for partial restores, or `verify` when complete. Unexpected objects
in strict mode cause failure. This check does not write to the database or S3,
does not quiesce writers, and does not constitute an online atomic snapshot.
