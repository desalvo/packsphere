# OCI Distribution adapter (experimental)

The registry supports monolithic and resumable uploads, private repositories, scoped Bearer challenges, catalog, referrers and protected deletion. See [OCI lifecycle and verified clients](OCI_LIFECYCLE.md).

Example monolithic upload via curl:

```bash
D=$(sha256sum layer.tar | cut -d' ' -f1)
curl --fail-with-body -X POST -H "Authorization: Bearer $PACKSPHERE_TOKEN" \
  --data-binary @layer.tar "https://packages.example.org/v2/mytenant/myproject/blobs/uploads/?digest=sha256:$D"
```

Avoid making the prototype publicly writable. Require TLS and ingress body-size limits.


### r43 OCI inventory
Maintenance inventory: `GET /api/oci/{tenant}/{repository}/uploads/maintenance?limit=100&after=<upload_uuid>` lists expired upload IDs and byte counts with `next_cursor` for paging, as well as `active_sessions`, `active_bytes`, `expired_sessions`, and `reclaimable_bytes`. Requires publish authorization. Dry-run cleanup remains the default for POST.
