# Recovery readiness gate — r114

The read-only recovery readiness gate validates attested inputs and the durable local staging checkpoint, then checks explicitly supplied operator evidence. It **does not start services or activate anything**.

Run `python -m packsphere.recovery_readiness ATTESTATION BUNDLE S3_EXPORT STAGING_DIR` to obtain JSON and exit status 3 (not ready), 2 (invalid input), or 0 (ready for **manual** activation). Supply `--postgres-verified --s3-verified --secrets-verified --writers-stopped --operator-approved` only after separately checking each condition. When an S3 bucket configuration is attested, supply `--bucket-configuration PATH --bucket-configuration-verified` after verifying its actual application.

Flags are operator statements, **not independently collected remote proofs**. A 0 return code is not a certification that the deployment is safe to start. It only means the local checkpoint and the declared checks are consistent. Keep writers stopped and perform a separate operational review before activation. The remote PostgreSQL state, S3 target, and credentials are not rechecked by this tool.
