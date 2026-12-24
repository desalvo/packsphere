"""First-use configuration, legacy examples and existing database credentials."""

import os
from pathlib import Path
import re
import secrets
import stat
import subprocess
import sys
from urllib.parse import quote

from fastapi.testclient import TestClient
from pydantic import ValidationError
import pytest
import yaml

from packsphere.app import create_app
from packsphere.config import Settings

ROOT = Path(__file__).resolve().parents[1]
INIT = ROOT / "scripts/init_compose_env.py"
FIELDS = ("POSTGRES_PASSWORD", "PACKSPHERE_JWT_SECRET", "PACKSPHERE_BOOTSTRAP_PASSWORD")


def env_values(path):
    return dict(line.split("=", 1) for line in path.read_text().splitlines() if line and not line.startswith("#"))


def test_new_compose_configuration_is_private_and_never_overwritten(tmp_path):
    defaults = env_values(ROOT / ".env.example")
    assert all(defaults[key] == "" for key in FIELDS)
    env_file = tmp_path / ".env"

    def initialize():
        return subprocess.run(  # noqa: S603 - fixed local script in an isolated directory
            [sys.executable, INIT], cwd=tmp_path, capture_output=True
        )

    first = initialize()
    assert first.returncode == 0
    assert not first.stdout and not first.stderr
    assert stat.S_IMODE(env_file.stat().st_mode) == 0o600
    original = env_file.read_bytes()
    values = env_values(env_file)
    assert set(values) == set(defaults)
    assert len({values[k] for k in FIELDS}) == len(FIELDS)
    assert all(re.fullmatch(r"[a-f0-9]{64,}", values[k]) for k in FIELDS)
    retry = initialize()
    assert retry.returncode and env_file.read_bytes() == original
    assert all(values[key].encode() not in retry.stdout + retry.stderr for key in FIELDS)


@pytest.mark.parametrize("field", ["jwt_secret", "bootstrap_password", "database_url", "query"])
@pytest.mark.parametrize("prefix", ["change-this-", "REPLACE_WITH_"])
def test_legacy_examples_are_rejected_without_logging_credentials(field, prefix):
    secret = prefix + secrets.token_hex(24)
    if field in ("database_url", "query"):
        encoded = "%" + format(ord(secret[0]), "x") + quote(secret[1:])
        if field == "query":
            value = f"postgresql+psycopg:///packsphere?password={encoded}"
        else:
            value = f"postgresql+psycopg://user:{encoded}@localhost/packsphere"
        field = "database_url"
    else:
        value = secret
    with pytest.raises(ValidationError) as rejected:
        Settings(**{field: value})
    for diagnostic in (str(rejected.value), repr(rejected.value)):
        assert "input_value=" not in diagnostic and secret[-12:] not in diagnostic


def test_invalid_database_url_does_not_echo_parser_input():
    fragment = secrets.token_hex(24)
    with pytest.raises(ValidationError, match="Invalid PostgreSQL connection URL") as rejected:
        Settings(database_url=f"postgresql://localhost:bad-{fragment}/packsphere")
    assert fragment not in str(rejected.value)


def test_compose_entrypoint_checks_password_before_postgres_init(tmp_path):
    services = yaml.safe_load((ROOT / "docker-compose.yml").read_text())["services"]
    db = services["postgres"]
    for key in FIELDS:
        service = db if key == "POSTGRES_PASSWORD" else services["packsphere"]
        assert ":?" in service["environment"][key]
    # Compose translates escaped dollar signs before handing the arguments to sh.
    command = [part.replace("$$", "$") for part in db["entrypoint"]] + db["command"]
    marker = tmp_path / "ran"
    stub = tmp_path / "docker-entrypoint.sh"
    stub.write_text('#!/bin/sh\n[ "$#" = 1 ] && [ "$1" = postgres ] && touch ran\n')
    stub.chmod(0o700)

    def run(value):
        env = {"POSTGRES_PASSWORD": value, "PATH": f"{tmp_path}:{os.defpath}"}
        result = subprocess.run(  # noqa: S603 - tracked Compose guard with a local stub
            command, cwd=tmp_path, env=env, capture_output=True
        )
        if value:
            assert value.encode() not in result.stdout + result.stderr
        return result.returncode

    for prefix in ("change-this-", " REPLACE_WITH_"):
        assert run(prefix + secrets.token_hex(24)) != 0
    assert run("") != 0 and not marker.exists()
    assert run(secrets.token_hex(32)) == 0 and marker.exists()


def test_worker_and_existing_database_do_not_require_new_bootstrap_credentials(tmp_path):
    Settings(database_url="postgresql+psycopg:///packsphere", bootstrap_password="", jwt_secret="")
    original = secrets.token_hex(24)
    config = dict(
        database_url=f"sqlite:///{tmp_path}/site.db",
        storage_root=str(tmp_path / "storage"),
        jwt_secret=secrets.token_hex(48),
        bootstrap_user="administrator",
    )
    with TestClient(create_app(Settings(**config, bootstrap_password=original))):
        pass
    with TestClient(create_app(Settings(**config, bootstrap_password=""))) as client:
        login = client.post("/api/login", json={"username": config["bootstrap_user"], "password": original})
        assert login.status_code == 200
