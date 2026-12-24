"""Private registry round trip on an opt-in disposable GitHub-hosted runner."""

import base64
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tarfile

import pytest

from ephemeral_credentials import TEST_PASSWORD

pytest_plugins = ["test_oci_oras"]


@pytest.mark.skipif(
    os.environ.get("PACKSPHERE_OCI_CLIENT_LAB") != "1" or os.environ.get("RUNNER_ENVIRONMENT") != "github-hosted",
    reason="Requires a disposable hosted runner and an explicit opt-in",
)
def test_private_image_clients(tmp_path, private_registry):
    registry, ca, client = private_registry
    assert re.fullmatch(r"127\.0\.0\.1:[0-9]+", registry)
    docker_ca = Path("/etc/docker/certs.d") / registry
    podman_ca = tmp_path / "certs"
    podman_ca.mkdir(mode=0o700)
    shutil.copyfile(ca, podman_ca / "ca.crt")
    config = tmp_path / ".docker"
    config.mkdir(mode=0o700)
    creds = config / "config.json"
    creds.touch(mode=0o600)
    password = TEST_PASSWORD
    encoded = base64.b64encode(f"admin:{password}".encode()).decode()
    creds.write_text(json.dumps({"auths": {}}))
    env = {
        "PATH": os.environ["PATH"],
        "HOME": str(tmp_path),
        "DOCKER_CONFIG": str(config),
        "SSL_CERT_FILE": str(ca),
        "NO_PROXY": "127.0.0.1",
    }

    def run(*args, separate_env=None, output=subprocess.PIPE, stdin=None):
        binary = shutil.which(args[0])
        assert binary
        result = subprocess.run(  # noqa: S603 - fixed programs on disposable CI runner
            [binary, *args[1:]],
            cwd=tmp_path,
            env=separate_env or env,
            timeout=120,
            stdout=output,
            input=stdin,
            stderr=subprocess.PIPE,
            check=False,
        )
        assert result.returncode == 0, (
            args,
            result.stderr.decode(errors="replace").replace(password, "***").replace(encoded, "***"),
        )
        return result.stdout

    def version(*args):
        return run(*args).decode().strip()

    podman = ("sudo", "-n", "/usr/bin/podman")
    access = ("--authfile", str(creds), "--cert-dir", str(podman_ca))
    evidence = {
        "source_sha": os.environ["GITHUB_SHA"],
        "run_id": os.environ["GITHUB_RUN_ID"],
        "docker": version("docker", "version", "--format", "{{.Client.Version}}"),
        "podman": version(*podman, "--version"),
        "apptainer": version("apptainer", "--version"),
    }
    source = tmp_path / "packsphere-fixture.txt"
    data = b"PackSphere private cross-client transfer\n"
    source.write_bytes(data)
    with tarfile.open(tmp_path / "rootfs.tar", "w") as archive:
        archive.add(source, arcname=source.name)
    first, second = (f"{registry}/demo/tools:{tag}" for tag in ("docker", "podman"))
    # Never overwrite existing trust settings. Only the ephemeral loopback port gets this CA.
    run("sudo", "-n", "mkdir", "-p", str(docker_ca.parent))
    run("sudo", "-n", "mkdir", str(docker_ca))
    try:
        run("sudo", "-n", "install", "-m", "0644", str(ca), str(docker_ca / "ca.crt"))
        run("docker", "login", "--username", "admin", "--password-stdin", registry, stdin=(password + "\n").encode())
        assert registry in json.loads(creds.read_bytes())["auths"]
        run("docker", "image", "import", "rootfs.tar", first)
        inspect = ("docker", "image", "inspect", "--format", "{{json .RootFS.Layers}}", first)
        layers = json.loads(run(*inspect))
        assert len(layers) == 1
        run("docker", "push", first)
        assert client.get("/v2/demo/tools/manifests/docker").status_code == 401
        run("docker", "image", "rm", first)
        run("docker", "pull", first)
        assert json.loads(run(*inspect)) == layers
        run(*podman, "pull", *access, first)
        run(*podman, "push", "--format", "oci", *access, first, "docker://" + second)
        assert client.get("/v2/demo/tools/manifests/podman").status_code == 401
        run(
            "apptainer",
            "pull",
            "--disable-cache",
            "result.sif",
            "docker://" + second,
            separate_env={**env, "APPTAINER_DOCKER_USERNAME": "admin", "APPTAINER_DOCKER_PASSWORD": password},
        )
        entries = run("apptainer", "sif", "list", "result.sif").decode().splitlines()
        partitions = [line.split("|")[0].strip() for line in entries if "squashfs" in line.lower()]
        assert len(partitions) == 1 and partitions[0].isdigit(), entries
        with (tmp_path / "result.squashfs").open("xb") as dest:
            run("apptainer", "sif", "dump", partitions[0], "result.sif", output=dest)
        assert run("unsquashfs", "-cat", "result.squashfs", source.name) == data
    finally:
        creds.unlink(missing_ok=True)
        run("sudo", "-n", "rm", "-f", str(docker_ca / "ca.crt"))
        run("sudo", "-n", "rmdir", str(docker_ca))
    evidence.update(layer=layers[0], payload_sha256=hashlib.sha256(data).hexdigest(), verified=True)
    (Path(os.environ["RUNNER_TEMP"]) / "oci-clients.json").write_text(json.dumps(evidence, indent=2) + "\n")
    print(json.dumps(evidence))
