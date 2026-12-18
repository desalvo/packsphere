# packsphere — portable AI-independent handoff (UAHP v1.0)

Repository: [desalvo/packsphere](https://github.com/desalvo/packsphere). Authorized branch: `main`.

**Important: source_import_pending.** The current repository contains the protocol and recovery checkpoints, **not** PackSphere source code. Do not use the GitHub status as evidence of a working application release.

Latest verified **local** source candidate: `PackSphere-0.1.0-r326-cumulative.zip` (40,009,195 bytes; SHA-256 `0a1fc9519d747f9b2016c8bf4b1f56d835d60bfa7c2fc77cef5580a3880e8f37`). Based on r325. r325 full suite: **1539 passed, 1 warning** (not rerun fully after r326). r326 selected tests: **33 passed**, optimized release gate PASS. Source still not committed to GitHub.

Historical weighted scope completion estimate: **44.2% = 85.82/194**, not remotely verified or RC readiness. Ruff, PostgreSQL/S3 and HA/DR live gates remain incomplete; B08–B13 open. See [r326 evidence](.handoff/source-recovery-r326.md), [r325 evidence](.handoff/source-recovery-r325.md).

## Next tasks
- **PS-01:** import all reviewed source/tests/manuals into GitHub, preserving the existing UAHP root and .handoff history. Validate against exact remote SHA and avoid unreviewed binaries/secrets.
- **PS-02:** reconcile baseline, B01–B41, full CI/Ruff and release-gate results on imported SHA.
- **PS-03:** complete B08–B13 and remaining release candidate/infrastructure gates.

Read [AGENTS.md](AGENTS.md), [.handoff/PROTOCOL.md](.handoff/PROTOCOL.md), [.handoff/state.json](.handoff/state.json), [.handoff/tasks.json](.handoff/tasks.json), [.handoff/history.jsonl](.handoff/history.jsonl), [AI_RESUME_PROMPTS.md](AI_RESUME_PROMPTS.md). GitHub is authoritative; ChatGPT Library is a versioned backup only. Never force push/merge/tag/release/deploy or claim tests on an unimported source.
