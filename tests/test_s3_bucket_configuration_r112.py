import json
import pytest
from packsphere.s3_bucket_configuration import capture, verify, restore, BucketConfigurationError, OPERATIONS


class Missing(Exception):
    response = {"Error": {"Code": "NoSuchBucketPolicy"}}


class Client:
    def __init__(self):
        self.calls = []

    def __getattr__(self, name):
        if name.startswith("get_"):

            def get(**kwargs):
                self.calls.append(name)
                if name == "get_bucket_versioning":
                    return {"Status": "Enabled"}
                if name == "get_bucket_policy":
                    return {"Policy": '{"Version":"2012-10-17"}'}
                raise Missing()

            return get
        if name.startswith("put_"):
            return lambda **kwargs: self.calls.append((name, kwargs))
        raise AttributeError(name)


def test_capture_verify_preview(tmp_path):
    cli = Client()
    path = tmp_path / "config.json"
    capture(cli, "bucket", path)
    assert path.stat().st_mode & 0o777 == 0o600
    assert verify(path)["configuration"]["policy"]["present"]
    outcome = restore(cli, "bucket", path)
    assert outcome["dry_run"] and "policy" in outcome["would_apply"]
    assert not any(isinstance(x, tuple) for x in cli.calls)


def test_tamper_rejected(tmp_path):
    path = tmp_path / "config.json"
    capture(Client(), "bucket", path)
    data = json.loads(path.read_text())
    data["bucket"] = "wrong"
    path.write_text(json.dumps(data))
    with pytest.raises(BucketConfigurationError):
        verify(path)


def test_mismatch_and_refuse_partial(tmp_path):
    path = tmp_path / "config.json"
    cli = Client()
    capture(cli, "bucket", path)
    with pytest.raises(BucketConfigurationError, match="identity"):
        restore(cli, "other", path, apply=True)
    with pytest.raises(BucketConfigurationError, match="non-exact"):
        restore(cli, "bucket", path, apply=True)
    assert not any(isinstance(x, tuple) for x in cli.calls)


def test_no_overwrite(tmp_path):
    path = tmp_path / "config.json"
    capture(Client(), "bucket", path)
    with pytest.raises(BucketConfigurationError):
        capture(Client(), "bucket", path)


def test_read_failure_fails_closed(tmp_path):
    class Broken(Client):
        def get_bucket_policy(self, **kwargs):
            raise RuntimeError("offline")

    with pytest.raises(BucketConfigurationError, match="Cannot capture"):
        capture(Broken(), "bucket", tmp_path / "config")
    assert not (tmp_path / "config").exists()
