# Recovery final S3 verification — r117

The coordinated recovery run now **fails closed** after uploading S3 objects. It requests a strict, read-only comparison of all remote objects against the attested export, and explicitly rejects a report that is missing a `complete: true` result, reports extra or missing objects, or reports fewer verified objects than the attestation. Existing local staging is retained for manual diagnosis and an explicit later resume. A successful upload count alone does not establish correctness.

The readiness gate applies the same report-completeness rule to independent remote verification. An operator attestation does not override a remote mismatch. These changes do not provide a coherent online PostgreSQL/storage backup, physical fencing of isolated writers, or automated activation. Stop writers, verify PostgreSQL and secrets independently, and rehearse the complete workflow before any production use.
