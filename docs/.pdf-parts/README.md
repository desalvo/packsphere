# PDF manuals stored byte-for-byte in portable chunks

The GitHub connector cannot upload each 3.6 MB PDF in one request. The original, unchanged PDF bytes are stored in `docs/.pdf-parts/<name>/000.part` … `004.part`. Each part is a binary Git blob; the reconstruction manifest includes the original SHA-256 and length.

Run `python scripts/restore_pdf_manuals.py` from the repository root. The script verifies every reconstructed PDF by SHA-256 and fails closed on missing/corrupt parts. Run `python scripts/restore_pdf_manuals.py --check` to validate existing PDFs.

A one-time GitHub Actions workflow attempts to commit the verified PDFs directly under `docs/`. If repository Actions permissions or branch rules prevent that push, the original bytes remain in these Git objects and the manual restore command still works. This packaging is not a license to bypass quality or release checks.

**Use the full manuals instead:** [complete PDF download index](../MANUALS.md). These fragments are internal, not user-facing documentation.
