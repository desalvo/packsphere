# Signed RPM package validation (r138)

With an active signer policy, publish and rollback verify each RPM through `rpmkeys --checksig --verbose` using trusted public keys independently provisioned into the worker RPM database. Digest-only packages and unknown signers are refused. No remote keys are automatically imported. Without an explicit signing policy the existing unsigned behavior remains. Real DNF integration is not certified.
