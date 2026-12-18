from packsphere import s3_bucket_configuration as config
import pytest


def test_compare_remote_rejects_wrong_bucket(tmp_path):
    source = tmp_path / "metadata.json"
    source.write_text("{}")
    with pytest.raises(config.BucketConfigurationError):
        config.compare_remote(object(), "other", source)


def test_compare_remote_detects_mismatch(monkeypatch):
    monkeypatch.setattr(
        config,
        "verify",
        lambda _: {"bucket": "b", "configuration": {name: {"present": False} for name, *_ in config.OPERATIONS}},
    )

    class Client:
        def __getattr__(self, key):
            if key == config.OPERATIONS[0][1]:
                return lambda **kwargs: {"Policy": "{}"}

            def missing(**kwargs):
                exc = RuntimeError("missing")
                exc.response = {"Error": {"Code": "NoSuchBucketPolicy"}}
                raise exc

            return missing

    # The first operation is policy; versioning may be represented as empty.
    result = config.compare_remote(Client(), "b", "ignored")
    assert result["complete"] is False
    assert "policy" in result["mismatches"]


def test_compare_remote_exact_all_present(monkeypatch):
    operations = config.OPERATIONS
    values = {"policy": {}, "versioning": {"Status": "Enabled"}}
    for name, _, _, _ in operations:
        if name not in values:
            values[name] = {"enabled": True}
    monkeypatch.setattr(
        config,
        "verify",
        lambda _: {
            "bucket": "b",
            "configuration": {name: {"present": True, "value": values[name]} for name, *_ in operations},
        },
    )

    class Client:
        def __getattr__(self, method):
            for name, getter, _, field in operations:
                if method == getter:
                    return lambda _name=name, _field=field, **kwargs: {
                        ("Policy" if _name == "policy" else "Status" if _name == "versioning" else _field): (
                            "{}" if _name == "policy" else "Enabled" if _name == "versioning" else values[_name]
                        )
                    }
            raise AttributeError(method)

    result = config.compare_remote(Client(), "b", "ignored")
    assert result["complete"] and result["verified_properties"] == len(operations)
