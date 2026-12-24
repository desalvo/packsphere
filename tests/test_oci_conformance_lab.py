"""Strict, credential-free reporting for upstream Distribution 1.1.1."""

import json
from xml.etree import ElementTree as ET

import pytest

from lab.oci_conformance import EXPECTED_SKIPS, evidence


def report():
    suite = ET.Element("testsuite")
    prefix = "OCI Distribution Conformance Tests "
    for category, passed in (("Pull", 23), ("Push", 26), ("Content Discovery", 15), ("Content Management", 9)):
        for index in range(passed):
            ET.SubElement(suite, "testcase", name=f"{prefix}{category} test {index}", status="passed")
    for name in sorted(EXPECTED_SKIPS):
        ET.SubElement(suite, "testcase", name=prefix + name, status="skipped")
    ET.SubElement(suite, "testcase", name="html custom reporter", status="passed")
    ET.SubElement(suite[0], "system-out").text = "Authorization: Bearer do-not-export"
    return suite


def check(tmp_path, suite, code=0):
    binary = tmp_path / "oci.test"
    binary.write_bytes(b"fixture")
    junit = tmp_path / "junit.xml"
    ET.ElementTree(suite).write(junit)
    return evidence(junit, tmp_path, binary, code)


def test_complete_report_excludes_logs(tmp_path, capsys):
    assert check(tmp_path, report()) == 0
    data = (tmp_path / "conformance.json").read_text()
    assert "do-not-export" not in data + capsys.readouterr().out
    result = json.loads(data)
    assert result["passed"] and len(result["cases"]) == 79
    assert result["counts"]["Push"] == {"passed": 26, "skipped": 3}


@pytest.mark.parametrize("defect", ["process", "failure", "xml_error", "missing", "extra", "skip_swap", "no_skips"])
def test_incomplete_or_inconsistent_report_fails(tmp_path, defect):
    suite = report()
    if defect == "failure":
        suite[0].set("status", "failed")
    elif defect == "xml_error":
        ET.SubElement(suite[0], "error")
    elif defect == "missing":
        suite.remove(suite[0])
    elif defect == "extra":
        suite.append(suite[0])
    elif defect == "skip_swap":
        # Identical per-category totals, but a mandatory Pull case did not run.
        skipped = next(c for c in suite if c.get("status") == "skipped" and "Pull Setup" in c.get("name"))
        skipped.set("status", "passed")
        suite[0].set("status", "skipped")
    elif defect == "no_skips":
        for case in suite:
            case.set("status", "passed")
    assert check(tmp_path, suite, code=int(defect == "process")) == 1
    assert not json.loads((tmp_path / "conformance.json").read_text())["passed"]
