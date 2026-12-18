# Storage architecture: local, NFS, CephFS and S3/Ceph RGW

PackSphere supports tenant-separated content-addressed generic artifacts on four backends.

| Backend | Generic blobs | APT/RPM metadata + generations | OCI registry storage |
|---|---|---|---|
| Local filesystem | Native | Native (single-writer) | Native (single-writer) |
| NFS mounted POSIX | Native | Native with compatible locks and atomic rename | Native with compatible locks |
| CephFS mounted POSIX | Native | Native with compatible locks and atomic rename | Native with compatible locks |
| S3 / Ceph RGW | Native with checksum verification | POSIX staging required; S3-native publication pending | POSIX staging required; S3-native OCI backend pending |

**This matrix is a functionality contract, not a performance or production certification.**
All artifact keys are `tenants/<tenant_id>/blobs/sha256/<first-two-hex>/<sha256>`; no arbitrary user input is used for object keys. S3 upload adds SHA-256 metadata; downloads recompute SHA-256 locally. S3 SSE-S3 (`AES256`) is enabled by default; use `none` only when an RGW endpoint cannot support SSE (validate the endpoint's encryption capabilities).

## Environment

```shell
PACKSPHERE_STORAGE_BACKEND=local # or nfs / cephfs / s3
PACKSPHERE_STORAGE_ROOT=/var/lib/packsphere
PACKSPHERE_S3_BUCKET=your-bucket
PACKSPHERE_S3_ENDPOINT_URL=https://rgw.example.org
PACKSPHERE_S3_REGION=us-east-1
PACKSPHERE_S3_ENCRYPTION=AES256
```

Use IAM roles or workload identity where available, otherwise mount a Kubernetes Secret containing `PACKSPHERE_S3_ACCESS_KEY` and `PACKSPHERE_S3_SECRET_KEY`. Never put credentials in Git, Docker images or ConfigMaps. Set a restrictive bucket policy and HTTPS. The S3 adapter requires `packsphere[s3]` and supports any compliant S3 endpoint; Ceph RGW compatibility must be tested against your actual cluster.

NFS and CephFS are **pre-mounted**; the application never invokes mount or requires privileged containers. With Kubernetes choose a working RWX provisioner/CSI StorageClass and mount the persistent volume at `/var/lib/packsphere` (wizard `PACKSPHERE_STORAGE_CLASS`). For Docker/Podman bind a pre-mounted host directory (`PACKSPHERE_HOST_STORAGE_MOUNT`). Validate cross-pod POSIX locking, atomic rename and fsync semantics for production. Local/RWO storage is only safe with a single writer instance.

**Not yet implemented:** per-tenant backend assignment/migration, S3-native OCI blob and APT/RPM index publication, replica consistency, S3 quota enforcement under concurrency, snapshot backup/restore and full production failover testing. S3 mode still needs persistent POSIX storage for OCI and APT/RPM indexes and generations. Do not remove it in S3 deployments.
