import json
import os
import pytest
from packsphere.signer_rotation import create_plan, validate_plan, main, _load
from packsphere.signing_policy import SigningPolicyError

OLD = "A" * 40
NEW = "B" * 40


def test_stage_transitions():
    p = create_plan({OLD}, {NEW})
    assert p["stages"][0]["active"] == [OLD, NEW]
    assert p["stages"][1]["active"] == [NEW]
    assert p["stages"][1]["retired"] == [OLD]
    assert validate_plan(p) == p


@pytest.mark.parametrize("old,new", [(set(), {NEW}), ({OLD}, set()), ({OLD}, {OLD})])
def test_invalid_sets(old, new):
    with pytest.raises(SigningPolicyError):
        create_plan(old, new)


def test_tampered_plan_rejected():
    p = create_plan({OLD}, {NEW})
    p["stages"][1]["active"] = [OLD]
    with pytest.raises(SigningPolicyError):
        validate_plan(p)


def test_cli_end_to_end(tmp_path, capsys):
    file = tmp_path / "rotation.json"
    assert main(["prepare", "--current", OLD, "--replacement", NEW, "--output", str(file)]) == 0
    assert file.stat().st_mode & 0o777 == 0o600
    assert main(["verify", str(file)]) == 0
    assert main(["stage", str(file), "--name", "overlap"]) == 0
    assert "ACTIVE=" + OLD + "," + NEW in capsys.readouterr().out
    assert main(["stage", str(file), "--name", "retired"]) == 0
    out = capsys.readouterr().out
    assert "ACTIVE=" + NEW in out and "RETIRED=" + OLD in out
    assert main(["prepare", "--current", OLD, "--replacement", NEW, "--output", str(file)]) == 2


def test_symlink_refused(tmp_path):
    f = tmp_path / "plan"
    f.write_text(json.dumps(create_plan({OLD}, {NEW})))
    l = tmp_path / "link"
    l.symlink_to(f)
    assert main(["verify", str(l)]) == 2


def test_bad_digest_rejected(tmp_path):
    p = create_plan({OLD}, {NEW})
    p["sha256"] = "0" * 64
    f = tmp_path / "plan"
    f.write_text(json.dumps(p))
    assert main(["verify", str(f)]) == 2
