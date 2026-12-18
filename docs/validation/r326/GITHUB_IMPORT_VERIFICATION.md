# PackSphere GitHub r326 import evidence

Date: 2026-12-18. Repository `desalvo/packsphere`, branch `main`.

- Application source commit: `e2d196f5fe6529ff8ef59311c486e6689dc9d814`.
- 782/782 Git blob SHA-1 hashes matched recovered original PackSphere r326 archive contents (excluding the pre-existing root UAHP files, preserved), including 719 text paths, 3 image paths and 60 binary PDF chunks.
- 12 PDF originals materialized on `main` at commit `9baaa2cce1231df6c0828aaed8da298ee0da1b83`, 12/12 Git PDF blob SHA checks matched archive originals.
- Original PDFs contained outdated r325 version strings; [workflow 50345448054](https://github.com/desalvo/packsphere/actions/runs/50345448054) regenerated 12 current r326 PDFs and passed `scripts/build_manuals.py --check`; commit `0a9ee230bb3e6a0ad7ef93c2b19dcbdedda28da3`.
- The package SHA-256 was `0a1fc9519d747f9b2016c8bf4b1f56d835d60bfa7c2fc77cef5580a3880e8f37`.
- CI quality [run 50345448101](https://github.com/desalvo/packsphere/actions/runs/50345448101): FAILED Ruff; release metadata passed, suite and packaging skipped.
- Historical local r325 full suite: 1539 passed; local r326 first-failure run: 171 passed, 1 failed on stale PDF metadata (before PDF fix), 1 warning.
- Weighted product planning completion estimate 44.2% (85.82/194) unchanged. B08–B13, full CI, PostgreSQL/S3 and HA/DR are still open; release candidate not ready.
- Source path/key/token scans were limited and not a complete security audit. No tags, release or deployments executed.
