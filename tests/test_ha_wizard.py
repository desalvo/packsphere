import os
from pathlib import Path
import base64

import yaml

from ephemeral_credentials import fresh_password
from script_runner import generate_config


def test_kubernetes_ha_wizard(tmp_path):
    env = dict(
        os.environ,
        PACKSPHERE_BOOTSTRAP_PASSWORD=fresh_password(),
        PACKSPHERE_DB_PASSWORD=fresh_password(),
        PACKSPHERE_DB_HOST="pg-rw.cluster",
        PACKSPHERE_PUBLIC_HOST="repo.example.org",
        PACKSPHERE_STORAGE_BACKEND="cephfs",
        PACKSPHERE_HA="true",
        PACKSPHERE_SETUP_MODE="kubernetes",
        PACKSPHERE_STORAGE_CLASS="ceph-rwx",
        PACKSPHERE_RECOVERY_WRITER_FENCING_RESOURCE="lab-fence",
    )
    result = generate_config(tmp_path, env)
    assert result.returncode == 0, result.stderr
    secret = yaml.safe_load((tmp_path / "k8s/bootstrap-secret.yaml").read_text())
    assert base64.b64decode(secret["data"]["PACKSPHERE_RECOVERY_WRITER_FENCING_RESOURCE"]) == b"lab-fence"
    docs = list(yaml.safe_load_all((tmp_path / "deployment.yaml").read_text()))
    assert any(d["kind"] == "PodDisruptionBudget" and d["spec"]["minAvailable"] == 1 for d in docs)
    assert any(d["kind"] == "PersistentVolumeClaim" and d["spec"]["accessModes"] == ["ReadWriteMany"] for d in docs)
    for d in docs:
        if d["kind"] == "Deployment":
            assert d["spec"]["replicas"] >= 2
            assert d["spec"]["template"]["spec"]["topologySpreadConstraints"][0]["minDomains"] == 2
    env["PACKSPHERE_STORAGE_BACKEND"] = "local"
    assert generate_config(tmp_path / "local", env).returncode != 0


def test_common_resource_and_pvc():
    root = Path(__file__).resolve().parents[1]
    compose = yaml.safe_load((root / "docker-compose.yml").read_text())
    for name, value in compose["services"].items():
        if name != "postgres":
            assert "PACKSPHERE_DATABASE_URL" in value["environment"]
            assert "PACKSPHERE_RECOVERY_WRITER_FENCING_RESOURCE" in value["environment"]
    for path in (root / "deploy").glob("*cronjob.yaml"):
        pod = yaml.safe_load(path.read_text())["spec"]["jobTemplate"]["spec"]["template"]["spec"]
        assert pod["containers"][0]["envFrom"] == [{"secretRef": {"name": "packsphere-env"}}]
        for volume in pod.get("volumes", []):
            if "persistentVolumeClaim" in volume:
                assert volume["persistentVolumeClaim"]["claimName"] == "packsphere-data"
