# Local PackSphere r326 recovery and release-gate validation

2026-12-18; **application source NOT YET imported into GitHub**.

Source candidate: `PackSphere-0.1.0-r326-cumulative.zip`; size 40,009,195 bytes; SHA-256 `0a1fc9519d747f9b2016c8bf4b1f56d835d60bfa7c2fc77cef5580a3880e8f37`; ZIP CRC verified.

Based on verified r325 (40,004,041 bytes; SHA-256 `247885cd29e0a59bade1fe628c2e4b938d18a79cf6058c71ed3454c8b9bf121b`).

Actual validations:
- r325 full local suite: **1,539 passed, 1 warning, 0 failed** (176.17 sec). This is **not** an r326 full-suite result.
- r326 33 selected tests passed (release contract, optimized gate, OCI, storage metering); Python compileall passed.
- `python -O scripts/check_release.py` passed r326.
- r326 fixes the previously undetected stale `desalvo/packsphere:0.1.0-r301` in `deploy/mirror-cronjob.yaml`; new gate validates qualified/unqualified image tags, .yml/.yaml nested manifests and cannot be bypassed with Python optimization.
- Ruff unavailable; PostgreSQL/S3, socket/infrastructure and HA/DR validation incomplete; B08-B13 open, RC NOT READY.

Recovery source was inspected for obvious secret-bearing file paths and has an EUPL-1.2 license; this **does not constitute a complete secret or dependency-license audit**.

Important: a sandbox-only copy cannot be declared the GitHub source of truth. This checkpoint records evidence and import instructions. The application source, tests, manuals and full backlog remain pending import to the public repository. Existing UAHP files must be preserved and updated in the verified source-import commit. Do not inflate GitHub completion percentage or claim that a test was run on its commit.
