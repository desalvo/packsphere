## r327 · 2026-12-24 · Current checkpoint

r327 adds cross-protocol quotas, transactional usage and publication recovery, optional integrated storage, readiness, stricter transport and packaging checks, and PostgreSQL/Garage labs. Single-host gates passed. Full CI and multi-host qualification remain separate.

**Product estimate 59.2%** (114.85/194, weighted model v1, previously 85.82/194). The planning estimate includes optional work. The release channel remains early. No tag, release or deployment. [Baseline CI 50356747081](https://github.com/desalvo/packsphere/actions/runs/50356747081) passed all four jobs at `2b1b776`. Check the quality workflow on the commit containing this checkpoint for the exact r327 regression and packaging results.

Read [evidence and remaining gates](validation/r327/RESULTS.md), [migration notes](OPERATIONS_R327_EN.md), [quota rules](QUOTA_ACCOUNTING_EN.md), [metering](METERING.md) and [the lab protocol](../tests/lab/README.md). Next validate loss of an independent node, network partition, fencing of direct clients and native signed client installs. Use isolated targets only. GitHub main is authoritative. Follow AGENTS.md and .handoff/PROTOCOL.md.

### Earlier checkpoints

## GitHub r326 — 2026-12-18 Safe import cleanup

- Applied reviewed Ruff `F401/E401` safe fixes in 18 app/script files; all 18 Git SHA-1 hashes verified, 43 warnings removed, 359 remain.
- Preview 50350434841 completed with **1554 tests passed and 2 warnings**, exact GitHub CI after commit pending.
- Strict full Ruff, B08–B13, PostgreSQL/S3 and HA/DR acceptance gates remain open. No RC/production status promotion. 44.2% unchanged.

## GitHub checkpoint: shared test fixtures (2026-12-18)

- Refactored 43 tests importing the same `test_core.client` fixture to use `tests/conftest.py`. This addresses historical F811/F401 errors without suppressing Ruff.
- 18 focused local tests passed. Full GitHub CI/coverage, package builds and actual lint reduction on this commit **pending**.
- Planning completion remains 44.2% (85.82/194). No RC or infrastructure acceptance asserted.

## Fixture-safe F401 cleanup checkpoint (2026-12-18)

- 92 test source files imported with exact Git blob SHA match against preview 50354450929.
- 131 F401 findings eliminated, Ruff preview total 252 → 121; 1564 tests passed (2 warnings).
- Not a new functional capability; weighted completion remains 44.2% / 85.82 of 194 planning points.
- Release tags continue to require zero Ruff issues and B08–B13 plus live PostgreSQL/S3/HA/DR gates remain open.
- New exact commit CI pending; no RC tag or production deployment.
