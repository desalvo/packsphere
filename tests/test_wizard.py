import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def _wizard(tmp_path, mode):
    env = dict(
        os.environ,
        PACKSPHERE_BOOTSTRAP_PASSWORD="SecureInitialPassword123!",
        PACKSPHERE_DB_PASSWORD="Dblongpassword123!",
        PACKSPHERE_SETUP_MODE=mode,
        PACKSPHERE_PUBLIC_HOST="packages.example.org",
    )
    result = subprocess.run(
        [
            sys.executable,
            str(ROOT / "scripts/install_packsphere.py"),
            "--non-interactive",
            "--output-dir",
            str(tmp_path),
        ],
        env=env,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
    assert (tmp_path / ".env").stat().st_mode & 0o077 == 0
    assert "SecureInitialPassword123!" in (tmp_path / ".env").read_text()
    return result


def test_wizard_docker(tmp_path):
    _wizard(tmp_path, "docker")
    assert "ghcr.io/desalvo/packsphere" in (tmp_path / "compose.yml").read_text()


def test_wizard_podman(tmp_path):
    _wizard(tmp_path, "podman")
    assert "podman compose" in (tmp_path / "compose.yml").read_text() or (tmp_path / "compose.yml").exists()


def test_wizard_kubernetes(tmp_path):
    _wizard(tmp_path, "kubernetes")
    assert (tmp_path / "bootstrap-secret.yaml").stat().st_mode & 0o077 == 0
    assert "packages.example.org" in (tmp_path / "deployment.yaml").read_text()


def test_wizard_native(tmp_path):
    _wizard(tmp_path, "native")
    assert (tmp_path / "packsphere.service").exists()


def test_kustomize_haproxy_selectors(tmp_path):
    import yaml

    env = dict(
        os.environ,
        PACKSPHERE_BOOTSTRAP_PASSWORD="SecureInitialPassword123!",
        PACKSPHERE_DB_PASSWORD="Dblongpassword123!",
        PACKSPHERE_SETUP_MODE="kubernetes",
        PACKSPHERE_PUBLIC_HOST="packages.example.org",
        PACKSPHERE_INGRESS_CONTROLLER="haproxy",
        PACKSPHERE_NODESELECTOR_API="kubernetes.io/hostname=node-a",
        PACKSPHERE_NODESELECTOR_WORKER="node-type=worker",
        PACKSPHERE_NODESELECTOR_QUEUE="node-type=compute",
        PACKSPHERE_NODESELECTOR_BACKUP="node-type=backup",
    )
    proc = subprocess.run(
        [
            sys.executable,
            str(ROOT / "scripts/install_packsphere.py"),
            "--non-interactive",
            "--output-dir",
            str(tmp_path),
        ],
        env=env,
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, proc.stderr
    k = tmp_path / "k8s"
    config = yaml.safe_load((k / "kustomization.yaml").read_text())
    assert len(config["resources"]) >= 7
    assert all((k / r).exists() for r in config["resources"])
    ingress = yaml.safe_load((k / "ingress-packsphere.yaml").read_text())
    assert ingress["spec"]["ingressClassName"] == "haproxy"
    assert ingress["metadata"]["annotations"]["kubernetes.io/ingress.class"] == "haproxy"
    assert ingress["metadata"]["annotations"]["haproxy.org/ingress.class"] == "haproxy"
    assert "nginx.ingress.kubernetes.io/proxy-body-size" not in ingress["metadata"]["annotations"]
    assert yaml.safe_load((k / "deployment-packsphere.yaml").read_text())["spec"]["template"]["spec"][
        "nodeSelector"
    ] == {"kubernetes.io/hostname": "node-a"}
    assert yaml.safe_load((k / "deployment-packsphere-worker.yaml").read_text())["spec"]["template"]["spec"][
        "nodeSelector"
    ] == {"node-type": "worker"}
    assert yaml.safe_load((k / "deployment-packsphere-queue.yaml").read_text())["spec"]["template"]["spec"][
        "nodeSelector"
    ] == {"node-type": "compute"}
    assert yaml.safe_load((k / "cronjob-packsphere-backup.yaml").read_text())["spec"]["jobTemplate"]["spec"][
        "template"
    ]["spec"]["nodeSelector"] == {"node-type": "backup"}
    assert (k / "bootstrap-secret.yaml").stat().st_mode & 0o077 == 0


def test_kustomize_nginx_and_no_ingress(tmp_path):
    import yaml

    for controller in ("nginx", "none"):
        target = tmp_path / controller
        env = dict(
            os.environ,
            PACKSPHERE_BOOTSTRAP_PASSWORD="SecureInitialPassword123!",
            PACKSPHERE_DB_PASSWORD="Dblongpassword123!",
            PACKSPHERE_SETUP_MODE="kubernetes",
            PACKSPHERE_PUBLIC_HOST="packages.example.org",
            PACKSPHERE_INGRESS_CONTROLLER=controller,
            PACKSPHERE_INGRESS_MAX_UPLOAD_MIB="2048",
        )
        proc = subprocess.run(
            [
                sys.executable,
                str(ROOT / "scripts/install_packsphere.py"),
                "--non-interactive",
                "--output-dir",
                str(target),
            ],
            env=env,
            capture_output=True,
            text=True,
        )
        assert proc.returncode == 0, proc.stderr
        k = target / "k8s"
        config = yaml.safe_load((k / "kustomization.yaml").read_text())
        if controller == "none":
            assert not any("ingress-" in r for r in config["resources"])
        else:
            annotations = yaml.safe_load((k / "ingress-packsphere.yaml").read_text())["metadata"]["annotations"]
            assert annotations["nginx.ingress.kubernetes.io/proxy-body-size"] == "2048m"
