# Authenticated offline recovery benchmarks (r301)

The benchmark restores a signed offline recovery set into a new local staging
directory, verifies its checkpoint and confirms that activation remains denied.
It measures the entire local rehearsal with a monotonic clock. It never imports
PostgreSQL, writes remote S3, activates secrets or starts services.

## Run and enforce a time budget

Reuse the private HMAC key that authenticated the source recovery set (32-4096
bytes, mode 0600). Keep the key out of reports and version control. Prepare an
existing trusted directory for report publication. Both staging destination and
report filename must be new. The CLI is also installed as
`packsphere-recovery-benchmark`.

```bash
mkdir -p reports
python -m packsphere.recovery_benchmark run ATTESTATION BUNDLE S3_EXPORT ./rehearsal-001 ./reports/drill-001.json --hmac-key-file ./hmac.key --budget-seconds 300
```

Add `--bucket-configuration BUCKET_CONFIG` when the signed set includes the
bucket configuration. The command requires authenticated inputs. Reports contain
an unpredictable run UUID, UTC start time, elapsed seconds, budget outcome,
source bundle digest and inventory counts. No source credentials or key bytes
are serialized. Report files are private, fsynced, published atomically without
replacement, and protected by HMAC-SHA256. A failure leaves no success report;
staging may remain for inspection. If a durability error happens after link
publication, a report can remain: verify it before deciding whether to keep it.

## Verify and compare

```bash
python -m packsphere.recovery_benchmark verify ./reports/drill-001.json --hmac-key-file ./hmac.key
python -m packsphere.recovery_benchmark history ./reports/drill-001.json ./reports/drill-002.json --hmac-key-file ./hmac.key --expected-bundle-sha256 BUNDLE_SHA256
```

History authenticates every report under one key, rejects duplicate run IDs and
mixed bundle digests, and produces best, median and worst durations, the latest
run and the number of budget violations. Input order does not define recency.
Pass explicit report files; no recursive scan is performed. Maximum: 1000 runs,
1 MiB per report. Symlinks, hardlinks, changed files, malformed counts, duplicate
JSON keys and nonfinite numbers are rejected. All paths and parent directories
must be trusted local operator-controlled paths.

Exit codes: **0** = valid and within budget; **1** = valid but over budget
(history: at least one run over its recorded budget); **2** = validation or
execution failure. JSON on stdout supports CI. A budget is an assessment after
the rehearsal, not a cancellation timeout. Failed rehearsals do not enter the
success history. Keep separate incident logs for failed attempts.

## Scope and remaining gates

This is an offline rehearsal duration, not production RTO or RPO. Matching the
bundle digest does not imply the same hardware or load. Control those variables
when comparing runs. HMAC proves possession of a shared key, not an independent
third-party certification. The real PostgreSQL/S3 restoration, external writer
freeze, fault injection and multinode HA gates remain open. Existing v1 drill
reports stay compatible with `recovery_drill verify-report`; they are not
accepted as authenticated benchmark reports.
