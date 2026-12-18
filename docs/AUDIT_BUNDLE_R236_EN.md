# PackSphere r236 — multi-file audit archival

```sh
python -m packsphere.audit_cli export-bundle /backup/audit-tenant-1 --tenant 1 --page-size 500 --hmac-key-file /secure/audit.key
python -m packsphere.audit_cli verify-bundle /backup/audit-tenant-1 --hmac-key-file /secure/audit.key --require-authentication
```

The destination directory must not exist. Individual pages are bounded to 8 MiB; lower the page size if a page exceeds that. The verifier checks manifest/page HMACs, SHA-256 digests, ordering, cursors, counts, tenant, and unexpected files. Preserve the **whole directory**. This feature does not certify universal transactional coverage of all administrative API operations. Data already pruned by retention cannot be recovered. A safety limit of 100000 pages applies.
