# PackSphere 0.1.0 · Stable build r333

## Select a build

The stable channel identifies the build under review. Publication is a separate operation. Check the source commit, run number and SHA-256 digests in qualification.json before installing. Use the package tested on your target distribution. Keep the previous package and its configuration with a verified backup. Stop writers before capture and rehearse the restore on isolated storage. An operating system package downgrade alone cannot undo data changes.

## Upgrade and rollback

CI exercises upgrades from r327 through r332 on Ubuntu, Debian, Rocky Linux 9 and Rocky Linux 10. For each baseline, check initial installation, upgrade, rollback and a second upgrade. Confirm the revision and channel at /api/info. Run packsphere-backup --once and packsphere-audit --once with the site's settings. Successful completion now returns zero. Check the backup record and the audit log before restarting the schedule.

## Mirror operations

Each remote inventory rejects duplicate files and conflicts between a file and a directory in either order. Control characters, invalid FTP directory entries and S3 keys outside the requested prefix stop the transfer. Review the remote listing before retrying. Use explicit FTPS for credentials. Anonymous FTP provides no transport protection. Prefer HTTPS with a trusted source.

## Acceptance boundaries

Use the two independent virtual machine trials for failover and fencing. Verify site-specific storage and network behavior separately before deployment. Keep paid plans disabled by default. Stripe tests simulate the provider. FatturaPA exports the reviewed XML locally. No payment, fiscal issuance or transmission is part of this build procedure.
