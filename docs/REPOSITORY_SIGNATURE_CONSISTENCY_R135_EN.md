# APT signing consistency — r135

APT metadata is rejected when Release.gpg and InRelease have different verified signing fingerprints, even without an explicitly pinned key.
