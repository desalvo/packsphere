"""Exact absent-setting recovery requires explicit opt-in and provider support."""

import pytest
from packsphere import s3_bucket_configuration as cfg


class Missing(Exception):
    response = {"Error": {"Code": "NoSuchBucketPolicy"}}


class MockS3:
    def __init__(self, configured=None):
        self.configured = set(configured or ())
        self.deleted = []

    def __getattr__(self, name):
        if name.startswith("get_"):
            prop = next((n for n, getter, _, _ in cfg.OPERATIONS if getter == name), None)

            def get(**kwargs):
                if prop == "versioning":
                    return {}
                if prop in self.configured:
                    if prop == "policy":
                        return {"Policy": "{}"}
                    return {dict((n, p) for n, _, _, p in cfg.OPERATIONS)[prop]: {}}
                raise Missing()

            return get
        if name.startswith("delete_"):

            def delete(**kwargs):
                self.deleted.append(name)

            return delete
        raise AttributeError(name)


def test_explicit_absent_restore_deletes_only_present_properties(tmp_path):
    src = tmp_path / "source.json"
    cfg.capture(MockS3(), "example", src)
    target = MockS3({"policy", "lifecycle"})
    with pytest.raises(cfg.BucketConfigurationError, match="non-exact"):
        cfg.restore(target, "example", src, apply=True)
    assert not target.deleted
    result = cfg.restore(target, "example", src, apply=True, allow_delete_absent=True)
    assert result["deleted_absent"] == ["policy", "lifecycle"]
    assert target.deleted == ["delete_bucket_policy", "delete_bucket_lifecycle"]


def test_no_op_on_already_absent_destination(tmp_path):
    src = tmp_path / "source.json"
    cfg.capture(MockS3(), "example", src)
    result = cfg.restore(MockS3(), "example", src, apply=True, allow_delete_absent=True)
    assert result["deleted_absent"] == []


def test_failure_during_delete_requires_operator(tmp_path):
    src = tmp_path / "source.json"
    cfg.capture(MockS3(), "example", src)

    class Broken(MockS3):
        def delete_bucket_policy(self, **kw):
            raise RuntimeError("disconnected")

    with pytest.raises(cfg.BucketConfigurationError, match="Partial restore"):
        cfg.restore(Broken({"policy"}), "example", src, apply=True, allow_delete_absent=True)
