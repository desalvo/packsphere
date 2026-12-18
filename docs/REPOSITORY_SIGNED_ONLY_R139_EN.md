# Strict signed repository deployment (r140)

Set `PACKSPHERE_REQUIRE_SIGNED_REPOSITORIES=true` and supply `PACKSPHERE_REPOSITORY_SIGNERS_ACTIVE` with trusted, verified full GPG fingerprints. At startup of any publication or rollback, missing or malformed active signer policy is rejected. Legacy unsigned operation is available only when strict mode is not enabled. Treat this as a deployment-wide security control and set identical environment on every worker.

The policy does not provision or rotate private keys; deployment must maintain approved GPG keyrings and RPM trusted key databases. RPM package verification uses the worker host's RPM trust database and does not cryptographically bind every package signer to the full allowlisted metadata fingerprint. Do not claim production-grade end-to-end signing without that binding and live APT/DNF tests. Audit mutation atomicity remains outside this feature.
