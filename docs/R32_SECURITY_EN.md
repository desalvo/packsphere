# PackSphere OCI hardening r32

This release contains safeguards for POSIX-backed OCI registries. These checks do not establish complete OCI conformance, S3-native publishing, or production HA.

1. Reject symlinked upload sessions
2. Reject symlinked upload session parts
3. Reject oversized preexisting partial uploads
4. Block symlinked OCI blob downloads
5. Verify SHA256 on OCI blob reads
6. Reject symlinked manifest descriptors
7. Validate descriptor sizes before hash
8. Verify descriptor SHA256 integrity
9. Reject symlinked OCI manifest files
10. Verify SHA256 of served OCI manifests
11. Reject symlinked tag pointers
12. Validate tag pointer digest syntax
13. Exclude symlinked tag entries
14. Filter malformed tag names
15. Reject symlinked OCI final blob paths
16. Reject symlinked monolithic blob paths
17. Reject symlinked immutable manifest destination
18. Reject symlinked mutable tag destination
19. Preserve explicit OCI HTTP failures
20. Keep tenant-scoped quota serialization
21. Preserve atomic immutable blob replacement
22. Update release metadata and documentation
