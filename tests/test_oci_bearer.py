"""Issuer pinning, response limits and credential separation for OCI reader jobs."""

import io
from urllib.error import HTTPError

import pytest

from packsphere import oci_remote_pull as remote
from packsphere.oci_replica import validate_definition, ReplicaError
from test_oci_remote_pull import FakeOpener, make_graph


REALM = "https://issuer.example/token"
SERVICE = "registry.example"
AUTH = {"bearer_realm": REALM, "bearer_service": SERVICE}
CHALLENGE = f'Bearer realm="{REALM}",service="{SERVICE}",scope="repository:org/image:pull"'
REGISTRY = "https://registry.example"


def denied(url, challenge=CHALLENGE):
    return HTTPError(url, 401, "Unauthorized", {"WWW-Authenticate": challenge}, io.BytesIO())


@pytest.mark.parametrize(
    "challenge",
    [
        CHALLENGE.replace("issuer", "other"),
        CHALLENGE.replace(SERVICE, "other"),
        CHALLENGE.replace("pull", "push"),
        CHALLENGE.replace("image", "other"),
        CHALLENGE + ',realm="https://other.invalid/token"',
        CHALLENGE + ',extra="unknown"',
        CHALLENGE.replace("Bearer", "Basic"),
    ],
)
def test_untrusted_issuer_never_contacted(tmp_path, monkeypatch, challenge):
    seen = []

    class Deny:
        def open(self, request, timeout):
            seen.append(request.full_url)
            raise denied(request.full_url, challenge)

    monkeypatch.setattr(remote, "build_opener", lambda *a: Deny())
    with pytest.raises(remote.PullError):
        remote.pull_registry(REGISTRY, "org/image", "latest", tmp_path / "layout", **AUTH)
    assert seen == [REGISTRY + "/v2/org/image/manifests/latest"]
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize(
    "body",
    [b'{"access_token":"one","token":"two"}', b'{"token":"a","token":"a"}', b" " * 65537, b'{"token":"invalid token"}'],
)
def test_invalid_response_is_never_replayed(tmp_path, monkeypatch, body):
    class Deny:
        def open(self, request, timeout):
            assert not request.get_header("Authorization")
            if request.full_url.startswith(REALM + "?"):
                return io.BytesIO(body)
            raise denied(request.full_url)

    monkeypatch.setattr(remote, "build_opener", lambda *a: Deny())
    with pytest.raises(remote.PullError):
        remote.pull_registry(REGISTRY, "org/image", "latest", tmp_path / "layout", **AUTH)


def test_refresh_on_expiry_and_layer_limits(tmp_path, monkeypatch):
    objects, digest = make_graph()
    calls = []

    class Renew(FakeOpener):
        def open(self, request, timeout):
            auth = request.get_header("Authorization")
            if request.full_url.startswith(REALM + "?"):
                assert not auth
                calls.append(request.full_url)
                return io.BytesIO(b'{"token":"first"}' if len(calls) == 1 else b'{"token":"second"}')
            if not auth or (auth == "Bearer first" and "/blobs/" in request.full_url):
                raise denied(request.full_url)
            return super().open(request, timeout)

    monkeypatch.setattr(remote, "build_opener", lambda *a: Renew(objects))
    out = remote.pull_registry(REGISTRY, "org/image", "latest", tmp_path / "layout", **AUTH)
    assert len(calls) == 2 and out["root_digest"] == digest
    with pytest.raises(remote.PullError, match="Layer"):
        remote.pull_registry(REGISTRY, "org/image", "latest", tmp_path / "fail", max_layer_bytes=2, **AUTH)
    assert not (tmp_path / "fail").exists()


def test_replica_source_auth_and_limits(tmp_path):
    token = tmp_path / "token"
    token.write_text("testtoken")
    token.chmod(0o600)
    config = dict(
        source_registry=REGISTRY,
        source_repository="org/image",
        source_reference="latest",
        source_bearer_realm=REALM,
        source_bearer_service=SERVICE,
        destination_registry=REGISTRY,
        destination_project="tool",
        destination_tenant="pool",
        destination_token_file=str(token),
        max_layer_bytes=2**30,
    )
    assert validate_definition(config) == config
    for extra in [
        dict(source_token_file=str(token)),
        dict(source_bearer_realm="http://issuer/token"),
        dict(max_layer_bytes=-1),
    ]:
        with pytest.raises(ReplicaError):
            validate_definition({**config, **extra})
