import os

from script_runner import generate_config


def _wizard(tmp_path, mode):
    env = dict(
        os.environ,
        PACKSPHERE_BOOTSTRAP_PASSWORD="SecureInitialPassword123!",
        PACKSPHERE_DB_PASSWORD="Dblongpassword123!",
        PACKSPHERE_SETUP_MODE=mode,
        PACKSPHERE_PUBLIC_HOST="packages.example.org",
    )
    result = generate_config(tmp_path, env)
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
    proc = generate_config(tmp_path, env)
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
        proc = generate_config(target, env)
        assert proc.returncode == 0, proc.stderr
        k = target / "k8s"
        config = yaml.safe_load((k / "kustomization.yaml").read_text())
        if controller == "none":
            assert not any("ingress-" in r for r in config["resources"])
        else:
            annotations = yaml.safe_load((k / "ingress-packsphere.yaml").read_text())["metadata"]["annotations"]
            assert annotations["nginx.ingress.kubernetes.io/proxy-body-size"] == "2048m"


def test_kubernetes_service_cannot_replace_the_api_port(tmp_path):
    from pathlib import Path
    import yaml

    _wizard(tmp_path, "kubernetes")
    for path in (Path(__file__).resolve().parents[1] / "deploy/kubernetes.yaml", tmp_path / "deployment.yaml"):
        objects = [d for d in yaml.safe_load_all(path.read_text()) if d]
        api = next(d for d in objects if d["kind"] == "Deployment" and d["metadata"]["name"] == "packsphere")
        service = next(d for d in objects if d["kind"] == "Service" and d["metadata"]["name"] == "packsphere")
        pod = api["spec"]["template"]["spec"]
        container = pod["containers"][0]
        assert pod["enableServiceLinks"] is False
        env = {item["name"]: item["value"] for item in container["env"]}
        assert env["PACKSPHERE_PORT"] == str(service["spec"]["ports"][0]["targetPort"])
        port = int(env["PACKSPHERE_PORT"])
        assert port == container["ports"][0]["containerPort"] == container["readinessProbe"]["httpGet"]["port"]
        assert port == container["livenessProbe"]["httpGet"]["port"]
