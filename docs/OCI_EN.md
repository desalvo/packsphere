# OCI Distribution adapter (experimental)

PackSphere r6 serves a **public-read, publish-token-write** subset of OCI Distribution API v2 at `/v2/{tenant}/{project}`. The endpoint supports `/v2/`, monolithic sha256 uploads (`POST /blobs/uploads/?digest=sha256:...`), blob GET/HEAD, image manifest PUT/GET/HEAD, and tag listing. OCI image manifests and indexes and Docker schema v2 manifests are accepted.

**Not yet OCI compliant for standard Docker/Podman push:** chunked/resumable POST/PATCH/PUT upload sessions, blob mounting, deletion/garbage collection, a standard Docker bearer-token challenge, registry error schema, multi-node upload coordination, complete manifest descriptor validation, fine-grained repository authorization, and usage/billing accounting are still missing. Read endpoints are public; **do not use this adapter for private images**. Push a manifest only using a tenant `publish` credential, and put the tenant/project in the repository path. Authentication credentials must never be embedded into image names.

Example monolithic upload via curl:

```bash
D=$(sha256sum layer.tar | cut -d' ' -f1)
curl --fail-with-body -X POST -H "Authorization: Bearer $PACKSPHERE_TOKEN" \
  --data-binary @layer.tar "https://packages.example.org/v2/mytenant/myproject/blobs/uploads/?digest=sha256:$D"
```

Avoid making the prototype publicly writable. Require TLS and ingress body-size limits.


### r43 OCI inventory
Maintenance inventory: `GET /api/oci/{tenant}/{repository}/uploads/maintenance?limit=100&after=<upload_uuid>` lists expired upload IDs and byte counts with `next_cursor` for paging, as well as `active_sessions`, `active_bytes`, `expired_sessions`, and `reclaimable_bytes`. Requires publish authorization. Dry-run cleanup remains the default for POST.
