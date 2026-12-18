# Repository maintenance (0.1.0-r16)

PackSphere validates package filenames, prohibits duplicate names and symlink inputs, and generates APT binary indexes for amd64 and arm64 when matching packages exist. Architecture-independent DEB packages are included in each generated index. These functions depend on `dpkg-deb` and `apt-ftparchive` installed in the publisher image.

`verify_generation(base, generation)` validates every file listed in the immutable SHA256SUMS manifest. `prune_generations(base, keep=3, dry_run=True)` previews candidates for retention and never removes CURRENT. Run maintenance only with a properly coordinated single writer on POSIX-lock-compatible storage; S3 or multi-writer distributed coordination is not yet supported. Pruning may remove rollback history; use backups and verify snapshots first.

This release does **not** certify signing, APT/DNF client installations, or multi-node atomicity. Treat as an early development release.
