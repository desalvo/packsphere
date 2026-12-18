# Trusted repository signer rotation (r136)

`SigningPolicy(active=frozenset({...}), retired=frozenset({...}))` validates administrator-provided 40/64 hexadecimal fingerprints. `verify_repository_signatures(..., policy=policy)` verifies detached or inline metadata with the configured local GnuPG keyring and rejects keys outside the active set, including retired keys. For APT, Release.gpg and InRelease must use the same signer. RPM repomd.xml.asc uses the same policy.

To rotate keys, distribute an updated *trusted* policy containing both old and new fingerprints, update clients and publishers, then retire the old fingerprint. Never derive active keys from untrusted downloaded artifacts. This implementation does not distribute public keys, manage private keys, verify individual RPM package signatures or automatically inject the policy into all publication paths; deploy and test these integrations separately before production.
