# Deployment guide (English)

PackSphere 0.1.0-r2 is a DEVELOPMENT preview. Only deploy behind trusted access controls. Docker/Podman, Kubernetes and Linux native are available as setup targets. The wizard creates configuration files, does not provision an external database or TLS certificate, and only starts services with `--apply`.

## Interactive wizard

```bash
python3 scripts/install_packsphere.py --mode docker --output-dir ./generated
# or --mode podman / kubernetes / native
```

The wizard asks for the initial administrator username/password (minimum 12 characters), PostgreSQL credentials, namespace and optional host, and generates a 0600 secret file and a random JWT signing secret. For automation, use `--non-interactive` with `PACKSPHERE_BOOTSTRAP_PASSWORD`, `PACKSPHERE_DB_PASSWORD`, and relevant environment variables; avoid putting passwords on command lines. Kubernetes mode expects a separately provisioned PostgreSQL database and a suitable PVC/storage class. Docker/Podman mode uses the generated Compose file with the image published on GHCR once CI has pushed that image. Native mode outputs a systemd service template: install the package, create the service user, provision PostgreSQL, copy its environment file to `/etc/packsphere/packsphere.env` mode 0600, and enable the unit.

**Important:** The bootstrap password only creates the administrator in a completely empty database. Changing it in a config file later does not reset an existing account. Log in with `POST /api/login`, then rotate through `POST /api/me/password`. Admin creates end users using `POST /api/users`; tenants and membership have separate endpoints. Remove bootstrap secret from environment after initialization where operationally practical.

## Repository publishing (experimental)

Publish requires `apt-ftparchive` from `apt-utils` or `createrepo_c` in the server image (not bundled in this image). First upload public `.deb`/`.rpm` artifacts through `POST /api/tenants/{slug}/artifacts/{name}?visibility=public`; publish through `POST /api/tenants/{slug}/publish` with `project`, `kind`, `channel`, `distribution`, `artifact_names`, and optionally `gpg_fingerprint`. **Do not use unsigned outputs for public distribution.** Current APT metadata only declares amd64 and not all package architectures. Production signing/key rotation and DNF/APT end-to-end client testing are pending. Current endpoint serves individual versioned metadata; read-side snapshot coherence and cleanup still require hardening before public use.

## Production blockers

Not implemented/validated: OIDC trust exchange, container OCI/Apptainer registry API, reliable transfer accounting, Stripe or other billing settlement, idempotent outbox, tenancy-enforced storage billing, complete schema-driven adapter plugin system, vulnerability and malware scanning, distributed publication locks, full UI, HA, backup/restore, TLS automation and EL9/EL10/Debian acceptance. Do not expose untrusted public upload.

## Ingress TLS certificate selection (r26)
Set `PACKSPHERE_INGRESS_TLS_SECRET` to a Kubernetes Secret in the same namespace as the Ingress to use a named TLS certificate. Leave it empty (default) to omit `spec.tls` and let the Ingress controller use its configured default certificate. The default certificate must be installed separately on the controller; omitting the TLS block does not guarantee HTTPS or TLS termination. Configure HTTPS redirects at the controller and verify the resulting endpoint. The wizard continues to support NGINX and HAProxy ingress classes and optional legacy annotations.
