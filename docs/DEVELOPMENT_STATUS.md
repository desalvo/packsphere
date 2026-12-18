[object Object]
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
