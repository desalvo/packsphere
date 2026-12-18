"""Regression: the shared imported pytest client fixture remains available."""


def test_shared_client_fixture_is_available(client):
    assert client.get("/healthz").json()["status"] == "ok"
