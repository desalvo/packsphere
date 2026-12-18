"""GitHub Actions OIDC trust exchange. Fail-closed allowlist and signed JWT checks."""
import json
import re
import jwt
from jwt import PyJWKClient

ISSUER = 'https://token.actions.githubusercontent.com'
JWKS = ISSUER + '/.well-known/jwks'


def verify_github_token(token: str, audience: str) -> dict:
    if len(token) > 12000:
        raise ValueError('OIDC token too large')
    header = jwt.get_unverified_header(token)
    if header.get('alg') != 'RS256':
        raise ValueError('Unsupported signing algorithm')
    key = PyJWKClient(JWKS, cache_jwk_set=True, lifespan=300).get_signing_key_from_jwt(token).key
    return jwt.decode(token, key, algorithms=['RS256'], audience=audience, issuer=ISSUER,
                      leeway=30, options={'require': ['exp', 'iat', 'sub', 'iss', 'aud']})


def _safe_git_ref(value: object) -> bool:
    """Allow immutable literal Git refs, never wildcard or control characters."""
    return (isinstance(value, str) and len(value) <= 256
            and bool(re.fullmatch(r"refs/(?:heads|tags)/[A-Za-z0-9_./-]+", value))
            and ".." not in value and "//" not in value and not value.endswith("/"))


def authorized_claims(claims: dict, rules_json: str, tenant: str, scope: str) -> bool:
    """Authorize an exact GitHub repository/ref/tenant/scope identity, fail closed."""
    if not isinstance(claims, dict) or not isinstance(tenant, str) or not isinstance(scope, str):
        return False
    # GitHub PR triggers may execute contributions from untrusted forks. Block them
    # regardless of whether a policy accidentally permits the matching ref.
    if claims.get('event_name') in ('pull_request', 'pull_request_target', 'merge_group'):
        return False
    if claims.get('event_name') not in ('push', 'workflow_dispatch', 'release', 'schedule'):
        return False
    if claims.get('repository_visibility') not in (None, 'private', 'internal', 'public'):
        return False
    try:
        rules = json.loads(rules_json)
    except (ValueError, TypeError):
        return False
    if not isinstance(rules, list) or len(rules) > 1000:
        return False
    for rule in rules:
        if not isinstance(rule, dict) or rule.get('tenant') != tenant:
            continue
        repo = rule.get('repository_id')
        if not isinstance(repo, str) or not re.fullmatch(r'[0-9]{1,20}', repo):
            continue
        ref = rule.get('ref')
        if not _safe_git_ref(ref):
            continue
        if any(claims.get(key) != rule.get(key) for key in ('repository_id', 'ref')):
            continue
        owner = rule.get('repository_owner_id')
        if owner is not None and (not isinstance(owner, str) or
                                  not re.fullmatch(r'[0-9]{1,20}', owner) or
                                  claims.get('repository_owner_id') != owner):
            continue
        workflow = rule.get('workflow_ref')
        if workflow is not None and (not isinstance(workflow, str) or
                                     len(workflow) > 500 or '*' in workflow or
                                     claims.get('job_workflow_ref') != workflow):
            continue
        allowed_events = rule.get('events')
        if allowed_events is not None and (not isinstance(allowed_events, list) or
                                           not allowed_events or
                                           any(event not in ('push', 'workflow_dispatch', 'release', 'schedule')
                                               for event in allowed_events) or
                                           claims['event_name'] not in allowed_events):
            continue
        allowed_scopes = rule.get('scopes')
        if not isinstance(allowed_scopes, list) or scope not in allowed_scopes:
            continue
        if not all(isinstance(item, str) and re.fullmatch(r'[a-z][a-z0-9_-]{0,63}', item)
                   for item in allowed_scopes):
            continue
        return True
    return False
