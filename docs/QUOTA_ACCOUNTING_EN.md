# Upload quotas and accounting

Apply the [upgrade instructions](OPERATIONS_R327_EN.md) before starting writers. All API instances need the same PostgreSQL database and the same OCI filesystem, including installations with an S3 artifact backend.

## What counts

| Upload | User charged | Tenant storage |
| --- | --- | --- |
| Named file | Authenticated uploader | Logical size per name, including aliases with identical contents |
| CI | Credential creator, or tenant owner for a GitHub OIDC exchange | Same rule as named files |
| OCI monolithic or resumable | First successful publisher of each repository blob, identified by OCI token subject or service credential creator | One copy per repository and SHA-256 digest |

The user cap covers all tenants and all active holds. The tenant cap includes named files, completed OCI blobs and all active holds. An OCI push to an existing blob keeps its owner. Old uploads with no reliable author remain charged to the tenant alone. Staged bytes, manifests, mirrors and generated repository indexes are outside this storage metric. Mirrored or manually copied OCI payload files affect the tenant inventory but have no inferred upload event or individual owner.

The usage endpoint exposes `storage_breakdown`, the total `storage_bytes`, cumulative automatic `upload_bytes` and separate `ledger_totals` including manual adjustments. The events feed preserves old positive file IDs and uses negative ledger IDs for OCI. A manual adjustment cannot use a reserved automatic upload key.

## Recovery

PostgreSQL admission acquires the global user lock before the tenant lock and recomputes usage after journal preparation. The locks remain held through the storage write and metadata commit. SQLite is intended for standalone use.

The OCI journal and prospective owner are durable before rename. A crash after rename can leave a prepared intent. Present files still consume quota. Confirmed journal status, ledger, outbox and the normal successful upload audit commit together. When an interrupted upload is recovered, the verifier confirms the journal and posts the missing usage pair after checking location, length and SHA-256. It does not invent an original HTTP success.

1. Preview pending entries with `packsphere-publication-scheduler --once --oci-only --dry-run`.
2. Review the report. Apply verified entries with `packsphere-publication-scheduler --once --oci-only --apply-verified`.
3. Check older committed entries with `packsphere-oci-metering-reconcile --tenant-id 1`. Substitute the correct tenant. Add `--apply` only after review. The report is bounded by `--limit`, with a maximum of 10,000 rows. Truncation leaves historical entries unchecked.
4. Check delivery pairs using `packsphere-usage-reconcile --tenant-id 1`. Investigate missing files and digest mismatches separately. These tools never recreate missing bytes.

For verification set `PACKSPHERE_TEST_POSTGRES_URL` to a disposable PostgreSQL database whose role can create schemas and run `python -m pytest -q tests/test_quota_postgres.py tests/test_quota_ownership.py`. Each PostgreSQL test creates and removes its own randomly named schema.
