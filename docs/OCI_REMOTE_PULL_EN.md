# Verified remote OCI pull (r84)

`packsphere-oci-remote-pull https://registry.example namespace/image stable /secure/new-oci-layout --token-file /secure/registry-token` downloads a remote OCI graph into a **new** directory. Only HTTPS registries are accepted; redirects are rejected and bearer tokens must be stored in a restricted (0600) file. Manifest and layer digests are checked; a maximum download byte budget limits total traffic. The temporary staging directory is removed on failure. Existing layouts are never overwritten.

Use `packsphere-oci-layout-import /secure/new-oci-layout https://packsphere.example tenant project --tag stable --token-file /secure/publish-token` to publish through the PackSphere registry API and retain destination quotas and RBAC. See [pinned Bearer negotiation, replication and layer limits](OCI_LIFECYCLE.md).
