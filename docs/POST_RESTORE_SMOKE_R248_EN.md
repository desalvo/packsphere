# PackSphere r248: post-restore smoke verification

Run after an authorized recovery, with a read-only account:

```bash
python -m packsphere.post_restore_smoke https://packsphere.example --token-file /secure/token --expected-revision 248 --tenant demo
```

The command performs only GET requests, except for POST /api/login if explicitly supplied username/password. It checks health, product identity, exact revision, identity, authorized tenants and optional artifact listing. Exit 0 indicates the checks passed, 2 indicates failure. HTTPS is required by default; redirects are rejected, especially to avoid forwarding bearer tokens. Secret files must be private regular files, with no symlinks or hardlinks, and cannot change during reading. This is an application-level smoke check, not a consistency proof for distributed recovery.
