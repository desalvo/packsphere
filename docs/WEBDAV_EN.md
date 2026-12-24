# Read-only remote mounts (WebDAV)

PackSphere exposes `https://YOUR_HOST/dav/` as a read-only WebDAV v1 endpoint. `PROPFIND` (depth 0/1), `GET`, `HEAD` and `OPTIONS` are supported. Modification methods are refused with HTTP 405. Run **only over HTTPS**, because WebDAV Basic credentials contain a bearer-like token.

## Generate a personal mount token

Sign in via `POST /api/login`. Load the returned session JWT into the local environment variable `PACKSPHERE_SESSION_TOKEN` from your secret manager. Replace `YOUR_HOST` with your server name. The shell passes the header to curl through standard input to keep the JWT out of the command arguments.

```sh
payload='{"label":"my-laptop","lifetime_minutes":1440,"tenants":["mytenant"],"projects":["mta"]}'
curl --fail --silent --show-error https://YOUR_HOST/api/me/dav-tokens \
  --header @- \
  --header 'Content-Type: application/json' \
  --data "$payload" <<EOF
Authorization: Bearer ${PACKSPHERE_SESSION_TOKEN:?}
EOF
```

The `token` is returned **once**. Store it in your OS keyring/secret manager. Use your PackSphere **username** for Basic auth and this WebDAV token as the **password**. Revoke it using `DELETE /api/me/dav-tokens/{id}`. Tokens are SHA-256 hashed at rest, expire and are individually revocable. `GET /api/me/dav-tokens` shows issued tokens without revealing secrets.

`tenants` omitted means all tenants currently accessible to that user; `projects` omitted means all projects under those tenants. Filters are snapshotted when a token is issued. Administrators may select multiple tenants; normal users may select only their tenant memberships, which are revalidated at each request. Project filters apply to `/repositories/` views, while `files/` exposes generic hosted artifacts.

## Layout

```
/dav/
  mytenant/
    files/                   (generic artifacts)
    repositories/
      mta/
        apt/stable/trixie/   (published repository files)
```

Repository directory listing is a **view of the existing POSIX repository metadata**, not a full OCI registry filesystem abstraction. OCI blobs and manifests are still accessed using OCI Distribution APIs. On S3/Ceph RGW, generic hosted files are read via the object adapter, but repository metadata still requires POSIX until native S3 publication is implemented.

## rclone mount (Linux)

Create an rclone remote of type **webdav**, vendor **other**, URL `https://YOUR_HOST/dav`, username `YOUR_PACKSPHERE_USERNAME`, password `YOUR_WEBDAV_TOKEN`. Then:

```sh
mkdir -p ~/packsphere
rclone mount packsphere: ~/packsphere --read-only --vfs-cache-mode off
```

`rclone` (and WebDAV clients on Windows/macOS) is a **separate client dependency**. You may mount an individual tenant with `packsphere:mytenant` or its repositories via `packsphere:mytenant/repositories`. For admin mounts, create a filtered token and mount the root. rclone config password storage should be protected.

## Limitations and safety

- No write, SFTP, NFS re-export, sync mutation, or FUSE driver is shipped by PackSphere.
- The WebDAV index is limited to 1000 entries per directory and does not offer recursive `Depth: infinity`.
- File download accounting is not yet integrated with the transactionally finalised billing pipeline.
- Sharing direct WebDAV access over public HTTP is unsafe. Configure an HTTPS Ingress and rate limits.
- Native client compatibility and load tests remain pending.
