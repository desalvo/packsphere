"""A skipped case needs its own successful rerun on the same commit and workflow."""

import hashlib
import json
from pathlib import Path
import pytest
import yaml

from scripts import product_acceptance as gate

ROOT = Path(__file__).resolve().parents[1]


def sample(monkeypatch):
    matrix = json.loads((ROOT / "docs/PRODUCT_ACCEPTANCE.json").read_text())
    reports = {}
    for group in gate.GROUPS:
        modules = {item.split("/")[1] for items in matrix.values() for item in items if item.startswith(group + "/")}
        passed = {module: [hashlib.sha256((group + module).encode()).hexdigest()] for module in modules}
        for module, names in gate.REQUIRED_CASES.get(group, {}).items():
            passed[module].extend(gate.case_id(module, name) for name in names)
        monkeypatch.setitem(gate.GROUPS, group, 1)
        reports[group] = dict(group=group, source_sha="1" * 40, run_id="12", passed=passed, skipped=[])
    reports["quality"]["skipped"] = [next(iter(reports["database"]["passed"].values()))[0]]
    return reports


def test_reconcile_and_reject_unverified_cases(monkeypatch):
    reports = sample(monkeypatch)
    assert gate.verify(reports)["objectives"] == 65
    reports["quality"]["skipped"] = ["0" * 64]
    with pytest.raises(ValueError, match="unverified"):
        gate.verify(reports)
    for field in ("run_id", "source_sha"):
        reports = sample(monkeypatch)
        reports["database"][field] = "2" * 40
        with pytest.raises(ValueError, match="mixed"):
            gate.verify(reports)
    for group in gate.GROUPS:
        reports = sample(monkeypatch)
        reports[group]["passed"].popitem()
        with pytest.raises(ValueError):
            gate.verify(reports)


def test_test_output_is_private(tmp_path, monkeypatch):
    monkeypatch.setenv("GITHUB_SHA", "1" * 40)
    monkeypatch.setenv("GITHUB_RUN_ID", "2")
    path = tmp_path / "local.xml"
    for state in ("failure", "error", "skipped", "system-out"):
        path.write_text(
            f'<testsuite><testcase classname="tests.test_live_recovery" name="private"><{state}>private</{state}></testcase></testsuite>'
        )
        if state == "system-out":
            assert "private" not in json.dumps(gate.collect("restore", [path]))
            with pytest.raises(ValueError, match="duplicate"):
                gate.collect("restore", [path, path])
        else:
            with pytest.raises(ValueError):
                gate.collect("restore", [path])


def test_lint_and_manual_checks_required_before_collecting_results():
    doc = yaml.safe_load((ROOT / ".github/workflows/ci.yml").read_text())
    jobs = doc["jobs"]
    steps = jobs["quality"]["steps"]
    commands = [s.get("run", "") for s in steps]
    index = next(i for i, cmd in enumerate(commands) if "product_acceptance.py quality" in cmd)
    assert "ruff check ." in commands[:index]
    assert "python scripts/build_manuals.py --check" in commands[:index]
    assert not any(s.get("continue-on-error") for s in steps)
    assert {"quality", "postgres", "browser", "virtual-ha", "packages"} <= set(jobs["qualification"]["needs"])


def test_original_weighted_scope_and_current_score():
    from decimal import Decimal

    model = json.loads((ROOT / "docs/PRODUCT_COMPLETION_BASELINE_V1.json").read_text(), parse_float=Decimal)
    items = model["capabilities"] + model["backlog"]
    weights = {row["id"]: row["weight"] for row in items}
    assert len(items) == len(weights) == 65
    digest = hashlib.sha256(json.dumps(weights, sort_keys=True).encode()).hexdigest()
    assert digest == "ddf9058a8426c7811d948394076955625db353b3ab8e0d476ff367356ec8728e"
    assert all(0 <= row["completion"] <= 1 for row in items)
    earned = sum(row["weight"] * row["completion"] for row in items)
    assert model["raw_points"] == {"total": 194, "earned": earned}
    assert model["estimate_percent"] == round(100 * earned / 194, 1)


def test_group_total_cannot_replace_the_mount_or_crash_probes(monkeypatch):
    for group, modules in gate.REQUIRED_CASES.items():
        for module, names in modules.items():
            for name in names:
                reports = sample(monkeypatch)
                cases = reports[group]["passed"][module]
                cases[cases.index(gate.case_id(module, name))] = "e" * 64
                with pytest.raises(ValueError, match="missing required case"):
                    gate.verify(reports)


def test_product_profile_keeps_weights_and_requires_both_vm_trials(monkeypatch):
    from scripts.qualify_rc import HA

    coverage = gate.verify(sample(monkeypatch))
    folder = ROOT / "docs/validation/r331/qualification"
    manifest = json.loads((folder / "qualification.json").read_text())
    sha, run = manifest["source_sha"], manifest["run_id"]
    pair = HA["verify"](folder, sha=sha, run_id=run)
    result = gate.completion(coverage, pair, sha, run)
    assert result["earned"] == result["total"] == 194
    assert result["percent"] == 100
    assert result["criteria"] == ["B16", "B18", "B39", "B40"]
    assert not any(
        result[k] for k in ("physical_fencing_tested", "provider_contacted", "issued", "production_authorized")
    )
    for name in pair:
        with pytest.raises(ValueError, match="missing VM pair"):
            gate.completion(coverage, {name: pair[name]}, sha, run)
    with pytest.raises(ValueError, match="VM evidence mismatch"):
        gate.completion(coverage, pair, sha, "1")
    with pytest.raises(ValueError, match="VM evidence mismatch"):
        gate.completion(coverage, pair, "0" * 40, run)
    with pytest.raises(ValueError, match="objective count"):
        gate.completion(dict(coverage, objectives=64), pair, sha, run)
