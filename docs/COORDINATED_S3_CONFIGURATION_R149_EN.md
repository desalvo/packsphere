# Coordinated S3 configuration restore — r149

The recovery staging command now supports `--apply-bucket-configuration` for explicit application of attested S3 configuration **after** verified S3 object recovery. Default remains preview-only. The destination must pass the configuration module preflight; partial application requires operator reconciliation. No service is activated and bucket settings are not automatically deleted.
