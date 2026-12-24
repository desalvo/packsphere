"""Check the virtual HA report pair against the strict production evidence gate."""

from datetime import datetime, timedelta
import json
from pathlib import Path
import runpy
import shutil

import pytest

from packsphere.production_gates import REQUIRED, evaluate

HERE = Path(__file__).resolve().parent
ARCHIVE = HERE.parents[2] / "docs/validation/r328/ha-virtual-ci"
SHA = "ad9f2240b055391900d17f47ff032aba06dfadda"
RUN = "51587991207"
export_evidence = runpy.run_path(str(HERE / "validate.py"))["export_evidence"]


@pytest.fixture
def reports(tmp_path):
    for name in ("crash.json", "fence.json"):
        shutil.copyfile(ARCHIVE / name, tmp_path / name)
    return tmp_path


def test_virtual_pair_satisfies_only_ha_checks(reports):
    now = max(datetime.fromisoformat(json.loads(p.read_text())["completed"]) for p in reports.glob("*.json"))
    export_evidence(reports, sha=SHA, run_id=RUN)
    evidence = json.loads((reports / "ha-evidence.json").read_text())
    assert evidence["targets"] == ["rc", "production"]
    assert evidence["physical_fencing_tested"] is False
    assert set(evidence["ha_billing"]) == {"multiworker_failover", "split_brain_fencing"}

    def passed(at):
        result = evaluate(evidence, now=at, report_dir=reports, require_reports=True)
        assert not result["ready"]
        return {
            check
            for domain, checks in REQUIRED.items()
            for check in checks
            if check not in result["domains"][domain]["missing_or_invalid"]
        }

    assert passed(now) == {"multiworker_failover", "split_brain_fencing"}
    assert not passed(now + timedelta(days=31))
    with (reports / "fence.json").open("ab") as stream:
        stream.write(b" ")
    assert "split_brain_fencing" not in passed(now)


def test_wrong_commit_cannot_export(reports):
    with pytest.raises(ValueError):
        export_evidence(reports, sha="0" * 40, run_id=RUN)
    assert not (reports / "ha-evidence.json").exists()


@pytest.mark.parametrize(
    "field, value",
    [
        ("result", "failure"),
        ("run_id", None),
        ("started", "invalid"),
        ("completed", "2026-12-24T11:00:00+00:00"),
    ],
)
def test_invalid_second_report_leaves_no_evidence(reports, field, value):
    path = reports / "fence.json"
    data = json.loads(path.read_text())
    if value is None:
        del data[field]
    else:
        data[field] = value
    path.write_text(json.dumps(data))
    with pytest.raises(ValueError):
        export_evidence(reports, sha=SHA, run_id=RUN)
    assert not (reports / "ha-evidence.json").exists()
