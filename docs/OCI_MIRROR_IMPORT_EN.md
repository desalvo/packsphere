# Verified OCI layout import — r83

PackSphere can now validate and import a local **OCI image layout** into an existing tenant registry through its authenticated OCI Distribution endpoints. This is a manual, operator-triggered import; **it is not yet a scheduled pull-through registry mirror**. A single root descriptor in `index.json` is supported, including multi-platform image indexes. Existing blobs are submitted through the normal authenticated registry path, where quota admission and publication rules apply. Importing files by copying them directly into `storage_root/oci` is unsupported and unsafe.

```
chmod 600 /secure/packsphere-publish-token
packsphere-oci-layout-import /srv/mirrors/oci-layout https://packsphere.example team image --tag stable --token-file /secure/packsphere-publish-token
```

Use `--dry-run` to validate recursively all reachable manifest and blob digests without sending any write requests. The command rejects symlinks in object paths, unsupported manifest media types, ambiguous multi-root selection, SHA-256 mismatches, plaintext registry HTTP and cross-origin HTTP redirects with credentials. Registry errors abort the import; a partially imported set of **unreferenced blobs** may remain and requires normal retention/reconciliation. No automatic rollback of remotely committed blobs is claimed. Authentication tokens should be scoped to the selected tenant/project, and stored in files with restrictive permissions.

## Distributed mirror exclusion

The Global Queue mirror worker holds a PostgreSQL **session advisory lock keyed by mirror name** across the entire mirror run, while independently retaining its job lease and the POSIX file lock. The lock refuses concurrent runs for the same named mirror across connected workers; SQLite workers are intentionally rejected for this mode. PostgreSQL connection loss releases its advisory lock: this is **not yet a complete storage-level fencing token**. The job's publication precheck remains in place, and operators must use durable shared storage with independently validated atomic rename and lock behavior. Cross-cluster active-active and NFS/CephFS distributed failure tests remain outstanding.

## Remaining integration

Automatic remote OCI registry discovery, registry-to-registry authentication refresh, scheduling an OCI-layout import through the mirror queue, multi-tag selection, incremental remote blob fetch, distributed publish fencing on shared storage, and live multi-node test coverage are not included in r83.


r88: Rejected publications discard only newly staged, unpublished snapshots. Published snapshots are retained for recovery if database commit fails.


### Digest-pinned upload integrity
The importer verifies the exact immutable payload bytes sent to the registry and rejects changed or unsafe objects, layers beyond the configured byte limit, and invalid token files. The destination still requires independent post-publication verification.

See [current streaming limits, scheduled replicas and issuer configuration](OCI_LIFECYCLE.md).
