"""A green summary cannot override source, payload, version or case-level failures."""

from copy import deepcopy
import json
from pathlib import Path
import pytest

from scripts import qualify_rc as gate

ARCHIVE = Path(__file__).resolve().parents[1] / "docs/validation/r328/qualification"


def load(name):
    return json.loads((ARCHIVE / (name + ".json")).read_text())


def test_oci_matrix_not_just_totals():
    report = load("conformance")
    gate.verify_oci(report)
    for field in ("name", "status"):
        invalid = deepcopy(report)
        invalid["cases"][0][field] = "changed"
        with pytest.raises(ValueError):
            gate.verify_oci(invalid)


def test_native_history():
    report = load("packsphere-upgrade-deb")
    gate.verify_native(report, "deb", "327", "328")
    with pytest.raises(ValueError):
        gate.verify_native(report, "deb", "328", "329")
    report["clients"]["debian"].pop()
    with pytest.raises(ValueError):
        gate.verify_native(report, "deb", "327", "328")


def test_dr_losses_and_report_origin():
    data = load("site-recovery")
    gate.verify_dr(data)
    for sha, run in (("0" * 40, data["run_id"]), (data["source_sha"], "1")):
        with pytest.raises(ValueError):
            gate.read(ARCHIVE / "site-recovery.json", sha, run)
    data["events"][1]["rpo_lost_writes"] = 1
    with pytest.raises(ValueError):
        gate.verify_dr(data)


def test_duplicated_fields_block_qualification(tmp_path):
    p = tmp_path / "report.json"
    p.write_text('{"source_sha":"other","source_sha":"candidate","run_id":"42"}')
    with pytest.raises(ValueError):
        gate.read(p, "candidate", "42")
