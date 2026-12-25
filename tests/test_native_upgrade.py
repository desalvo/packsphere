"""Negative controls for release evidence. No package manager or privileges required."""

import json
from pathlib import Path
import runpy

import pytest

MODULE = runpy.run_path(str(Path(__file__).resolve().parents[1] / "packaging/native_upgrade.py"))
OS_RELEASE = {"debian": "13", "ubuntu": "24.04", "rocky9": "9.7", "rocky10": "10.2"}


def record(directory, client, change=None):
    rows = [
        dict(client=client, release=OS_RELEASE[client], phase=phase, revision=revision)
        for phase, revision in zip(("install", "upgrade", "rollback", "reupgrade"), ("327", "328", "327", "328"))
    ]
    if change:
        change(rows)
    lines = ["unrelated command output", *(MODULE["MARKER"] + json.dumps(row) for row in rows)]
    (directory / (client + ".log")).write_text("\n".join(lines))


def produce(directory, fmt):
    destination = directory / "report.json"
    MODULE["report"](fmt, directory, "1" * 40, "2" * 40, "328", destination)
    return json.loads(destination.read_text())


@pytest.mark.parametrize("fmt,clients", [("deb", ("debian", "ubuntu")), ("rpm", ("rocky9", "rocky10"))])
def test_native_upgrade_evidence(tmp_path, fmt, clients):
    for client in clients:
        record(tmp_path, client)
    result = produce(tmp_path, fmt)
    assert set(result["clients"]) == set(clients)
    assert result["database"] == "SQLite"
    assert result["format"] == fmt
    assert "unrelated" not in json.dumps(result)


@pytest.mark.parametrize(
    "change",
    [
        lambda rows: rows.pop(2),
        lambda rows: rows.reverse(),
        lambda rows: rows[2].update(revision="328"),
        lambda rows: rows[1].update(client="ubuntu"),
        lambda rows: rows[0].update(password="must never be in a report"),
        lambda rows: [r.update(release="12") for r in rows],
    ],
)
def test_incomplete_or_unexpected_package_evidence_is_rejected(tmp_path, change):
    record(tmp_path, "ubuntu")
    record(tmp_path, "debian", change)
    with pytest.raises(ValueError):
        produce(tmp_path, "deb")
    assert not (tmp_path / "report.json").exists()


@pytest.mark.parametrize("revision", ["327", "328", "329", "330", "331", "332", "333"])
def test_schema_matches_installed_revision_even_on_rollback(revision):
    tables = {"users", "tenants", "artifacts"}
    sandbox = {"sandbox_events"}
    if revision != "327":
        tables.update(sandbox)
    MODULE["verify_schema"](tables, revision)
    for wrong in (tables ^ sandbox, tables - {"artifacts"}):
        with pytest.raises(ValueError):
            MODULE["verify_schema"](wrong, revision)


@pytest.mark.parametrize("old", [328, 329, 330, 331, 332])
def test_additional_upgrade_baselines_and_payload_hash(tmp_path, monkeypatch, old):
    import hashlib

    for client in ("rocky9", "rocky10"):
        record(
            tmp_path, client, lambda rows: [row.update(revision=str(int(row["revision"]) + old - 327)) for row in rows]
        )
    package = tmp_path / "candidate.rpm"
    package.write_bytes(b"fixture")
    monkeypatch.setenv("PACKSPHERE_TEST_PACKAGE", str(package))
    output = tmp_path / "evidence.json"
    MODULE["report"]("rpm", tmp_path, "1" * 40, "2" * 40, str(old + 1), output, str(old))
    assert json.loads(output.read_text())["packages"] == {
        "packsphere-rpm": hashlib.sha256(package.read_bytes()).hexdigest()
    }


def test_offline_client_accepts_exactly_the_qualified_baselines():
    import re
    from scripts.qualify_rc import BASELINES

    root = Path(__file__).resolve().parents[1]
    workflow = (root / ".github/workflows/ci.yml").read_text()
    client = (root / "packaging/upgrade-client.sh").read_text()
    builder = (root / "packaging/check-upgrade.sh").read_text()
    (matrix,) = re.findall(r"for revision in ([0-9 ]+); do", workflow)
    (allowed,) = re.findall(r'\[\[ "\$old" =~ (\S+) &&', client)
    assert matrix.split() == list(BASELINES)
    assert dict(re.findall(r"^  (\d+)\) baseline=([0-9a-f]{40}) ;;", builder, re.M)) == BASELINES
    candidate = int((root / "REVISION").read_text())
    assert all(int(old) < candidate and re.fullmatch(allowed, old) for old in BASELINES)
    for value in ("326", str(candidate), str(candidate + 1), "0329", "329x", "-1", ""):
        assert not re.fullmatch(allowed, value)


def test_debian_candidate_is_immutable_across_baselines(tmp_path):
    import os
    import subprocess
    from scripts.qualify_rc import BASELINES

    script = Path(__file__).resolve().parents[1] / "packaging/debian-candidate.sh"

    def stage(old, head):
        return subprocess.run(  # noqa: S603 - fixed fixture and repository-controlled revisions
            [
                "/bin/bash",
                "-euc",
                """
                set -o pipefail
                source "$1"
                checkout="$PWD"
                build_debian() {
                    mkdir -p "$2/dist"
                    printf '%s' "$PACKSPHERE_OLD_REVISION" > "$2/dist/package.deb"
                }
                stage_debian_candidate "$2" "$RUNNER_TEMP/$PACKSPHERE_OLD_REVISION"
                """,
                "stage",
                str(script),
                head,
            ],
            env=dict(os.environ, RUNNER_TEMP=str(tmp_path), PACKSPHERE_OLD_REVISION=old),
            capture_output=True,
        ).returncode

    package = tmp_path / "packsphere-debian13.deb"
    for old in BASELINES:
        assert stage(old, "1" * 40) == 0
        assert package.read_text() == next(iter(BASELINES))
    assert len(list(tmp_path.glob("*/dist/package.deb"))) == 1
    assert stage("327", "2" * 40) != 0
    package.write_bytes(b"changed")
    assert stage("327", "1" * 40) != 0
