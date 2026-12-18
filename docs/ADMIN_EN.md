# PackSphere — Administrator manual

Set a strong PACKSPHERE_JWT_SECRET of 32 or more characters and BOOTSTRAP_PASSWORD before first start. Keep storage backed up with the database. Restrict admin routes at the ingress, enforce TLS, rotate credentials and monitor volumes. Bootstrap admin is created only when the users table is empty. Never run publicly without additional rate limiting and robust download accounting.

Version 0.1.0-r1 · EUPL-1.2


### Native APT/RPM mirror distribution (0.1.0-r80)
Mirrored APT Release/InRelease/Packages and RPM repodata can be served unchanged from a verified read-only tenant snapshot at `/repositories/mirrors/{tenant}/{mirror}/{path}`. GET and HEAD accept a tenant-scoped `ps_` service token using bearer authentication or HTTP Basic with username `token`; configure credentials in apt auth.conf or DNF configuration instead of embedding them in the URL. No metadata signing, repository metadata regeneration, or OCI mirroring is performed. HTTPS is required for production.


### S3 export source readback / Controllo sorgente S3

`packsphere-s3-recovery export SOURCE /secure/export --verify-source-after` verifies the entire remote object inventory and hashes after exporting. It requires stopped writers and detects some concurrent changes, but cannot make the source snapshot atomic.


### Atomic publication journal recovery (r177)
The scheduled publication recovery worker now processes generic and OCI journals in one database transaction: either all verified transitions commit or none do. A failure during the OCI verification rolls back generic transitions already staged in the same sweep. Dry-run explicitly rolls back. External filesystem publication is not part of this transaction and still requires cooperating writers and real multinode validation.
