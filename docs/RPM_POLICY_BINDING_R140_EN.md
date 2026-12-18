# RPM package signer checks (r140)

When a signing allowlist is active, PackSphere verifies each RPM cryptographic signature using `rpmkeys --checksig --verbose`, then compares the reported OpenPGP key ID with the suffix of the configured active fingerprints. Unavailable, retired, unknown, or ambiguous key identifiers fail closed. RPM trust database provisioning remains an explicit operator responsibility.

**Security limitation:** an OpenPGP key ID is not a full cryptographic fingerprint. Operators must control the RPM trust database and verify imported full fingerprints out of band. This feature is not a substitute for isolated trust stores, transactional audit, or real package-client integration tests.
