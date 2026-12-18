# Authenticated production evidence — r152

The production admission gate can authenticate the entire evidence JSON using HMAC-SHA256 and a protected shared key. This prevents unnoticed changes to verifier identifiers, check results, timestamps, report names or digests after the manifest is signed. It does not prove that the verifier was independent, or that a live infrastructure test happened.

Prepare a random key with at least 32 bytes, stored outside the repository in a regular file accessible only to the owner (mode 0600). Use `packsphere.production_gates.authenticate_evidence(manifest, key_bytes)` to generate a signed manifest. Distribute the key only to trusted attestation producers and the validator.

Validate the manifest with:

`python -m packsphere.production_gates --strict --report-dir /secure/reports --authentication-key-file /secure/private/evidence.key evidence.json`

Failures are fail-closed. Key files must be regular, non-symlink files, mode 0600 or stricter, and between 32 and 4096 bytes. Authentication is opt-in for backward compatibility: production policies should require it. Use a separate key per trust domain and rotate keys through a controlled operational procedure; do not embed key material in archives, images or documentation.

Open requirements remain: physically enforced distributed fencing, consistent online backups, complete recovery, transactional audit, real repository-client qualification, HA and commercial payment/invoice integrations.
