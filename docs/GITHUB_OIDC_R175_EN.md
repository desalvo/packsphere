# GitHub Actions OIDC authorization — r175

PackSphere exchanges validated GitHub-issued OIDC tokens for short-lived, tenant-scoped credentials. The token is validated against the GitHub Actions issuer and configured audience using RS256 JWKS verification; the server then enforces an exact allowlist of numeric repository ID, Git ref, tenant and scope. Optional restrictions bind a numeric owner ID, `job_workflow_ref` and `events` to an exact policy entry.

Accepted triggers are `push`, `workflow_dispatch`, `release` and `schedule`; `pull_request`, `pull_request_target`, `merge_group` and unspecified event types are refused. Policy refs must be literal `refs/heads/...` or `refs/tags/...` with no wildcard, traversal, or control characters. Scope lists must contain literal lower-case scope identifiers. No repository-name wildcard is accepted.

Sample rule: `[{"tenant":"example","repository_id":"123","repository_owner_id":"456","ref":"refs/heads/main","events":["push"],"scopes":["upload"]}]`.

Set the existing `PACKSPHERE_GITHUB_OIDC_RULES` configuration value securely. Limit GitHub workflow permissions to `id-token: write` and the minimum repository permissions; pin reusable workflows to immutable commits when practical. Perform a real GitHub Actions exchange test before production. This software-level authorization layer does not certify GitHub connectivity, JWKS outages or infrastructure-level deployment.
