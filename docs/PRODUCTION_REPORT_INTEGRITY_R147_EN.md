# Production admission report integrity (r147)

Use `python -m packsphere.production_gates --report-dir /path/to/reports evidence.json` to bind declared SHA-256 claims to real regular files. The gate refuses absent, oversized, symlink or mismatched reports. This does not validate the report issuer identity or replace independent infrastructure tests.
