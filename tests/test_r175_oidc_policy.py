import json
import pytest
from packsphere.github_oidc import authorized_claims

BASE = {"repository_id": "123", "repository_owner_id": "456", "ref": "refs/heads/main", "event_name": "push"}
RULE = {
    "tenant": "production",
    "repository_id": "123",
    "repository_owner_id": "456",
    "ref": "refs/heads/main",
    "scopes": ["upload"],
}


def authorize(claims=None, rule=None):
    return authorized_claims(
        BASE if claims is None else claims, json.dumps([RULE if rule is None else rule]), "production", "upload"
    )


def test_restricted_identity_and_event():
    assert authorize()
    for event in ("pull_request", "pull_request_target", "merge_group", "unknown", None):
        assert not authorize({**BASE, "event_name": event})
    assert authorize({**BASE, "event_name": "workflow_dispatch"}, {**RULE, "events": ["workflow_dispatch"]})
    assert not authorize(BASE, {**RULE, "events": ["workflow_dispatch"]})


def test_no_ref_patterns_or_invalid_policy():
    for ref in (
        "refs/heads/*",
        "refs/heads/../admin",
        "refs/heads//main",
        "refs/pull/2/merge",
        "refs/heads/main/",
        "refs/heads/main\n",
    ):
        assert not authorize(BASE, {**RULE, "ref": ref})
    for scopes in ("upload", {"upload": True}, ["upload", None]):
        assert not authorize(BASE, {**RULE, "scopes": scopes})
    assert not authorize(BASE, {**RULE, "repository_id": 123})
    assert not authorize(BASE, {**RULE, "repository_owner_id": 456})


def test_exact_workflow_constraint():
    rule = {**RULE, "workflow_ref": "org/repo/.github/workflows/publish.yml@refs/heads/main"}
    assert not authorize(BASE, rule)
    assert authorize({**BASE, "job_workflow_ref": rule["workflow_ref"]}, rule)
    assert not authorize({**BASE, "job_workflow_ref": rule["workflow_ref"] + "-evil"}, rule)
