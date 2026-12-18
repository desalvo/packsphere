# Coordinated capture integrity, r120

The coordinated DB/POSIX plus S3 capture now rejects recovery attestations unless the recovery-set verifier explicitly returns `verified is True`. Unverified and malformed verification reports fail closed; the attestation is removed and the parent directory synchronized before propagating an error. After attestation verification, the coordinator rechecks the externally held writer freeze, synchronizes the attestation directory and checks the freeze again before reporting success. The capture destination must be new and private (mode 0700).

This remains an offline writer-frozen capture. Repeated assertions cannot replace a true durable distributed write-fence, and the process does not furnish an online consistent snapshot. A production recovery drill, distributed fencing and real PostgreSQL/Ceph RGW testing are still mandatory.
