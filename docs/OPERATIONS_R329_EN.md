# PackSphere 0.1.0 r329 · RC channel

## Before installation

Check the commit on GitHub and the RC qualification job on that same commit. Store the report with the installable files and compare their SHA-256 digests before use. The rc channel identifies a candidate under evaluation. It does not publish an image or authorize production use.

## Upgrade and rollback

Revision 329 retains the r328 schema. Quiesce writes, back up the database, secrets and data, verify recovery on an isolated target and check the migration plan. Follow the r328 instructions as well when starting from r327. Upgrade the API and workers together. Compare version, revision and channel at /api/info and check /readyz. Verify a private upload and a partial read after restart. If a check fails, keep writes blocked and restore matching software and data before admitting writers.

## Scope

CI uses two virtual machines per HA scenario, isolated recovery targets and a disposable Kubernetes cluster for restart testing. Verify TLS, storage and routing at the target site. S3 holds generic files and backups. OCI and repositories use POSIX storage. Downloads measure application sends. Commercial workflows stay in the simulator and documents have no fiscal validity.
