# Local capture source verification — r153

Pass `verify_local_sources=True` to `packsphere.coordinated_capture.capture()` to compare content fingerprints of the database file and artifact tree before and after capture. Symlinks, special files, and oversized trees are rejected. A trusted external writer freeze remains mandatory, and source files changing and reverting between the two scans cannot be detected. This feature does not implement online consistent backup.

Since r280 the optional witness is checked at each capture phase boundary (after the bundle, S3 export, bucket configuration and attestation) and before success, rather than only at the start and end. This still cannot detect writes reverted between checks.
