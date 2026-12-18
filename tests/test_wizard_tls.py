import os
import subprocess
import sys
from pathlib import Path
import yaml

ROOT = Path(__file__).resolve().parents[1]


def generate(tmp_path, controller="nginx", secret=""):
    env = os.environ.copy()
    env.update(
        PACKSPHERE_BOOTSTRAP_PASSWORD="test_password_with_length_123!",
        PACKSPHERE_PUBLIC_HOST="packages.example.org",
        PACKSPHERE_INGRESS_CONTROLLER=controller,
        PACKSPHERE_INGRESS_TLS_SECRET=secret,
    )
    p = subprocess.run(
        [
            sys.executable,
            str(ROOT / "scripts/install_packsphere.py"),
            "--mode",
            "kubernetes",
            "--non-interactive",
            "--output-dir",
            str(tmp_path),
        ],
        env=env,
        capture_output=True,
        text=True,
    )
    assert p.returncode == 0, p.stderr
    return yaml.safe_load((tmp_path / "k8s/ingress-packsphere.yaml").read_text())


def test_controller_default_tls_nginx(tmp_path):
    obj = generate(tmp_path)
    assert "tls" not in obj["spec"]
    assert obj["spec"]["rules"][0]["host"] == "packages.example.org"


def test_explicit_tls_secret_nginx(tmp_path):
    obj = generate(tmp_path, secret="packsphere-tls")
    assert obj["spec"]["tls"] == [{"hosts": ["packages.example.org"], "secretName": "packsphere-tls"}]


def test_controller_default_tls_haproxy(tmp_path):
    obj = generate(tmp_path, controller="haproxy")
    assert "tls" not in obj["spec"]
    assert obj["spec"]["ingressClassName"] == "haproxy"


def test_explicit_tls_secret_haproxy(tmp_path):
    obj = generate(tmp_path, controller="haproxy", secret="example-tls")
    assert obj["spec"]["tls"][0]["secretName"] == "example-tls"
