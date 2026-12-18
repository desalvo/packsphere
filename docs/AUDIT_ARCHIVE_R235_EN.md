# Multi-page audit archive — r235

Run `python -m packsphere.audit_cli archive-evidence FILE --tenant ID --page-size 1000 --hmac-key-file KEY` to write a watermark-bound multi-page JSON archive. Verify offline using `python -m packsphere.audit_cli verify-archive FILE --hmac-key-file KEY --require-authentication`. The private HMAC key must contain at least 32 bytes.

Each page carries cursors, watermark, SHA-256 digest, and optional HMAC-SHA256 authentication. The verifier rejects missing, out-of-order, tampered, or mixed-tenant pages and incomplete final pages. This does not certify that every application mutation emits a transactional audit record. Archive JSON is bounded at 8 MiB; split larger datasets into narrower exports. Gaps in row IDs may occur following retention and do not imply missing pages.
