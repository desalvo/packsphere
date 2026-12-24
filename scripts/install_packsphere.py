#!/usr/bin/env python3
"""Interactive deployment configuration generator. Never passes passwords as CLI arguments."""

import argparse
import getpass
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import tempfile


def ask(label, default="", secret=False):
    prompt = f"{label} [{default}]: " if default and not secret else f"{label}: "
    value = (getpass.getpass(prompt) if secret else input(prompt)).strip()
    return value or default


def atomic_private(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".new-")
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as out:
            out.write(text)
            out.flush()
            os.fsync(out.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def main():
    ap = argparse.ArgumentParser(description="PackSphere deployment wizard / configurazione guidata")
    ap.add_argument("--mode", choices=["docker", "podman", "kubernetes", "native"])
    ap.add_argument("--output-dir", type=Path, default=Path("./packsphere-deploy"))
    ap.add_argument("--non-interactive", action="store_true", help="Require environment supplied parameters")
    ap.add_argument(
        "--apply", action="store_true", help="Start Docker/Podman or kubectl deployment after files are generated"
    )
    args = ap.parse_args()

    def value(env, label, default="", password=False):
        supplied = os.environ.get(env)
        if supplied is not None:
            return supplied
        if args.non_interactive:
            return default
        return ask(label, default, secret=password)

    mode = args.mode or value("PACKSPHERE_SETUP_MODE", "Deploy mode (docker/podman/kubernetes/native)", "docker")
    if mode not in ("docker", "podman", "kubernetes", "native"):
        ap.error("Invalid deployment mode")
    user = value("PACKSPHERE_BOOTSTRAP_USER", "Initial administrator", "admin")
    password = value("PACKSPHERE_BOOTSTRAP_PASSWORD", "Initial administrator password", password=True)
    if len(password) < 12:
        ap.error(
            "Administrator password must contain at least 12 characters (use PACKSPHERE_BOOTSTRAP_PASSWORD in non-interactive mode)"
        )
    namespace = value("PACKSPHERE_NAMESPACE", "Kubernetes namespace", "packsphere")
    if not re.fullmatch(r"[a-z0-9]([-a-z0-9]*[a-z0-9])?", namespace):
        ap.error("Invalid namespace")
    host = value("PACKSPHERE_PUBLIC_HOST", "Public hostname (empty for no ingress)", "")
    if host and not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9.-]*", host):
        ap.error("Invalid hostname")
    public_base_url = value(
        "PACKSPHERE_PUBLIC_BASE_URL", "External HTTPS base URL", f"https://{host}" if host else "http://localhost:8000"
    ).rstrip("/")
    from urllib.parse import urlsplit

    parsed = urlsplit(public_base_url)
    if (
        parsed.scheme not in ("http", "https")
        or not parsed.hostname
        or parsed.username
        or parsed.password
        or parsed.path
        or parsed.query
        or parsed.fragment
        or (host and (parsed.scheme != "https" or parsed.hostname.lower() != host.lower()))
        or (parsed.scheme == "http" and parsed.hostname not in ("localhost", "127.0.0.1", "::1"))
    ):
        ap.error("Public base URL must be HTTPS and match public host (HTTP allowed only for loopback)")
    dbhost = value("PACKSPHERE_DB_HOST", "External PostgreSQL hostname (Kubernetes/native)", "postgres")
    dbname = value("PACKSPHERE_DB_NAME", "Database name", "packsphere")
    dbuser = value("PACKSPHERE_DB_USER", "Database username", "packsphere")
    dbpassword = value("PACKSPHERE_DB_PASSWORD", "PostgreSQL password", password=True) or secrets.token_urlsafe(28)
    if any(not re.fullmatch(r"[A-Za-z0-9_-]+", v) for v in (dbname, dbuser)):
        ap.error("Invalid database name/user")
    if any(x in dbhost for x in "\n\r /"):
        ap.error("Invalid database hostname")
    jwt = os.environ.get("PACKSPHERE_JWT_SECRET") or secrets.token_urlsafe(48)
    if len(jwt) < 32:
        ap.error("JWT secret is too short")
    upload_mib = int(value("PACKSPHERE_MAX_UPLOAD_MIB", "Maximum upload MiB", "500"))
    concurrency = int(value("PACKSPHERE_MAX_CONCURRENT_JOBS", "Global concurrent jobs", "4"))
    ingress_mib = int(value("PACKSPHERE_INGRESS_MAX_UPLOAD_MIB", "Ingress max upload MiB", "1500"))
    if upload_mib < 1 or concurrency < 1 or concurrency > 128 or ingress_mib < upload_mib:
        ap.error("Invalid upload or concurrency values")
    ingress_controller = value(
        "PACKSPHERE_INGRESS_CONTROLLER", "Ingress controller (nginx/haproxy/none)", "nginx"
    ).lower()
    if ingress_controller not in ("nginx", "haproxy", "none"):
        ap.error("Invalid ingress controller")
    ingress_class = value(
        "PACKSPHERE_INGRESS_CLASS", "Ingress class", "haproxy" if ingress_controller == "haproxy" else "nginx"
    )
    if not re.fullmatch(r"[a-z0-9]([-a-z0-9]*[a-z0-9])?", ingress_class):
        ap.error("Invalid ingress class")
    tls_secret = value(
        "PACKSPHERE_INGRESS_TLS_SECRET", "Optional Ingress TLS Secret (empty: controller default)", ""
    ).strip()
    if tls_secret and not re.fullmatch(r"[a-z0-9]([-a-z0-9]*[a-z0-9])?", tls_secret):
        ap.error("Invalid TLS secret name")
    legacy_ingress = value(
        "PACKSPHERE_INGRESS_LEGACY_ANNOTATIONS", "Enable legacy ingress class annotations (yes/no)", "yes"
    ).lower() in ("yes", "true", "1")

    def selectors(role):
        raw = value(
            "PACKSPHERE_NODESELECTOR_" + role.upper(), "Node selector " + role + " (key=value comma separated)", ""
        )
        result = {}
        for item in filter(None, (x.strip() for x in raw.split(","))):
            if "=" not in item:
                ap.error("Node selectors require key=value")
            k, v = item.split("=", 1)
            if (
                not re.fullmatch(r"[A-Za-z0-9]([A-Za-z0-9_.\-/]*[A-Za-z0-9])?", k)
                or len(k) > 253
                or not re.fullmatch(r"[A-Za-z0-9]([A-Za-z0-9_.-]*[A-Za-z0-9])?", v)
                or len(v) > 63
            ):
                ap.error("Invalid node selector " + item)
            result[k] = v
        return result

    backend = value("PACKSPHERE_STORAGE_BACKEND", "Artifact storage backend (local/nfs/cephfs/s3)", "local").lower()
    if backend not in ("local", "nfs", "cephfs", "s3"):
        ap.error("Invalid storage backend")
    s3_bucket = value("PACKSPHERE_S3_BUCKET", "S3 bucket (required for S3)", "") if backend == "s3" else ""
    s3_endpoint = (
        value("PACKSPHERE_S3_ENDPOINT_URL", "S3 endpoint (Ceph RGW compatible)", "") if backend == "s3" else ""
    )
    if backend == "s3" and not s3_bucket:
        ap.error("PACKSPHERE_S3_BUCKET is required")
    if s3_endpoint and not s3_endpoint.startswith("https://"):
        ap.error("S3 endpoint must use HTTPS")
    # These paths are pre-mounted by administrators; never perform privileged mounts in the app.
    storage_root = value("PACKSPHERE_STORAGE_ROOT", "Shared POSIX storage mount", "/var/lib/packsphere")
    if not storage_root.startswith("/") or "\n" in storage_root:
        ap.error("Storage root must be absolute")
    fence = os.getenv("PACKSPHERE_RECOVERY_WRITER_FENCING_RESOURCE", "packsphere-data")
    if not re.fullmatch(r"[a-zA-Z0-9._:-]{1,200}", fence):
        ap.error("Invalid PostgreSQL capture resource")
    ha = os.getenv("PACKSPHERE_HA", "false").strip().lower()
    if ha not in ("true", "false"):
        ap.error("PACKSPHERE_HA must be true or false")
    multi = ha == "true"
    if multi and (mode != "kubernetes" or backend not in ("cephfs", "nfs") or not dbhost or
                  dbhost in ("127.0.0.1", "localhost") or parsed.scheme != "https"):
        ap.error("HA requires Kubernetes, HTTPS, a shared PostgreSQL endpoint and a CephFS or NFS storage class")
    output = args.output_dir.resolve()
    output.mkdir(parents=True, exist_ok=True)
    # Use URI quoting for credentials; protect files from other users.
    from urllib.parse import quote

    dburl = f"postgresql+psycopg://{quote(dbuser, safe='')}:{quote(dbpassword, safe='')}@{dbhost}:5432/{dbname}"

    def envline(k, v):
        if any(c in v for c in "\r\n\x00"):
            ap.error("Newlines are not permitted in configuration")
        return f"{k}={v}\n"

    env = (
        envline("POSTGRES_PASSWORD", dbpassword)
        + envline("PACKSPHERE_JWT_SECRET", jwt)
        + envline("PACKSPHERE_BOOTSTRAP_USER", user)
        + envline("PACKSPHERE_BOOTSTRAP_PASSWORD", password)
        + envline("PACKSPHERE_DATABASE_URL", dburl)
        + envline("PACKSPHERE_RECOVERY_WRITER_FENCING_RESOURCE", fence)
        + envline("PACKSPHERE_PUBLIC_BASE_URL", public_base_url)
        + envline("PACKSPHERE_MAX_UPLOAD_BYTES", str(upload_mib * 1024**2))
        + envline("PACKSPHERE_MAX_CONCURRENT_JOBS", str(concurrency))
        + envline("PACKSPHERE_STORAGE_BACKEND", backend)
        + envline("PACKSPHERE_STORAGE_ROOT", "/var/lib/packsphere" if mode != "native" else storage_root)
        + envline("PACKSPHERE_S3_BUCKET", s3_bucket)
        + envline("PACKSPHERE_S3_ENDPOINT_URL", s3_endpoint)
    )
    atomic_private(output / ".env", env)
    if mode in ("docker", "podman"):
        source = Path(__file__).resolve().parents[1] / "docker-compose.yml"

        compose = source.read_text().replace(
            "    build: .",
            f"    image: ghcr.io/desalvo/packsphere:{(Path(__file__).resolve().parents[1] / 'VERSION').read_text().strip()}-r{(Path(__file__).resolve().parents[1] / 'REVISION').read_text().strip()}",
        )
        if backend in ("nfs", "cephfs"):
            compose = compose.replace(
                "artifact_data:/var/lib/packsphere",
                "${PACKSPHERE_HOST_STORAGE_MOUNT:?Set mounted host path}:/var/lib/packsphere",
            )
            with (output / ".env").open("a") as fh:
                fh.write(envline("PACKSPHERE_HOST_STORAGE_MOUNT", storage_root))
        (output / "compose.yml").write_text(compose)
        if backend == "s3":
            print("S3 credentials: configure IAM role/workload identity or environment secrets separately.")
            print("OCI and APT/RPM index storage still require persistent POSIX storage.")
        command = [mode, "compose", "--env-file", ".env", "-f", "compose.yml", "up", "-d"]
        print(f"Wrote {output}/.env and compose.yml (mode={mode})")
        print("Start: cd", output, "&&", " ".join(command))
    elif mode == "kubernetes":
        import base64
        from textwrap import dedent

        def b64(s):
            return base64.b64encode(s.encode()).decode()

        secret = dedent(f"""\
          apiVersion: v1
          kind: Namespace
          metadata:
            name: {namespace}
          ---
          apiVersion: v1
          kind: Secret
          metadata:
            name: packsphere-env
            namespace: {namespace}
          type: Opaque
          data:
            PACKSPHERE_DATABASE_URL: {b64(dburl)}
            PACKSPHERE_RECOVERY_WRITER_FENCING_RESOURCE: {b64(fence)}
            PACKSPHERE_MAX_CONCURRENT_JOBS: {b64(str(concurrency))}
            PACKSPHERE_MAX_UPLOAD_BYTES: {b64(str(upload_mib * 1024**2))}
            PACKSPHERE_JWT_SECRET: {b64(jwt)}
            PACKSPHERE_PUBLIC_BASE_URL: {b64(public_base_url)}
            PACKSPHERE_BOOTSTRAP_USER: {b64(user)}
            PACKSPHERE_BOOTSTRAP_PASSWORD: {b64(password)}
            PACKSPHERE_STORAGE_BACKEND: {b64(backend)}
            PACKSPHERE_S3_BUCKET: {b64(s3_bucket)}
            PACKSPHERE_S3_ENDPOINT_URL: {b64(s3_endpoint)}
        """)
        atomic_private(output / "bootstrap-secret.yaml", secret)
        try:
            import yaml
        except ImportError:
            ap.error("PyYAML is required to generate Kustomize Kubernetes manifests")
        source = (Path(__file__).resolve().parents[1] / "deploy/kubernetes.yaml").read_text()
        docs = [d for d in yaml.safe_load_all(source) if d]
        if multi:
            docs.append({"apiVersion":"policy/v1", "kind":"PodDisruptionBudget",
                         "metadata":{"name":"packsphere"},
                         "spec":{"minAvailable":1,"selector":{"matchLabels":{"app":"packsphere"}}}})
        resources = []
        kdir = output / "k8s"
        kdir.mkdir(parents=True, exist_ok=True)
        for doc in docs:
            kind = doc["kind"]
            name = doc["metadata"]["name"]
            doc["metadata"]["namespace"] = namespace if kind != "Namespace" else None
            if kind == "Namespace":
                doc["metadata"].pop("namespace", None)
                doc["metadata"]["name"] = namespace
            role = {
                "packsphere": "api",
                "packsphere-worker": "worker",
                "packsphere-queue": "queue",
                "packsphere-backup": "backup",
            }.get(name, name)
            if kind == "Deployment":
                spec = doc["spec"]["template"]["spec"]
                if multi:
                    doc["spec"]["replicas"] = max(2, doc["spec"]["replicas"])
                    doc["spec"]["strategy"] = {"type":"RollingUpdate","rollingUpdate":{"maxUnavailable":1,"maxSurge":1}}
                    spec["topologySpreadConstraints"] = [{"maxSkew":1,"topologyKey":"kubernetes.io/hostname",
                        "whenUnsatisfiable":"DoNotSchedule","minDomains":2,"labelSelector":doc["spec"]["selector"]}]
                select = selectors(role)
                if select:
                    spec["nodeSelector"] = select
            elif kind == "CronJob":
                select = selectors(role)
                if select:
                    doc["spec"]["jobTemplate"]["spec"]["template"]["spec"]["nodeSelector"] = select
            if kind == "PersistentVolumeClaim" and backend in ("nfs", "cephfs"):
                storage_class = value("PACKSPHERE_STORAGE_CLASS", "Kubernetes RWX StorageClass", "")
                if not storage_class:
                    ap.error("PACKSPHERE_STORAGE_CLASS required for NFS/CephFS")
                doc["spec"]["accessModes"] = ["ReadWriteMany"]
                doc["spec"]["storageClassName"] = storage_class
            if kind == "Ingress":
                if not host or ingress_controller == "none":
                    continue
                doc["spec"]["rules"][0]["host"] = host
                # Leaving the TLS secret unset delegates the certificate to the Ingress controller.
                # Keep a tls.hosts entry only when a named secret is requested.
                if tls_secret:
                    doc["spec"]["tls"] = [{"hosts": [host], "secretName": tls_secret}]
                else:
                    doc["spec"].pop("tls", None)
                doc["spec"]["ingressClassName"] = ingress_class
                annotations = {}
                if ingress_controller == "nginx":
                    annotations["nginx.ingress.kubernetes.io/proxy-body-size"] = f"{ingress_mib}m"
                else:
                    # HAProxy Tech controller does not document a per-Ingress hard request-body limit
                    # equivalent to nginx proxy-body-size. Preserve ingress maximum as metadata;
                    # configure an HAProxy frontend / policy independently.
                    annotations["packsphere.io/desired-max-upload-mib"] = str(ingress_mib)
                    annotations["haproxy.org/timeout-http-request"] = "10m"
                if legacy_ingress:
                    annotations["kubernetes.io/ingress.class"] = ingress_class
                    if ingress_controller == "haproxy":
                        annotations["haproxy.org/ingress.class"] = ingress_class
                doc["metadata"]["annotations"] = annotations
            if kind in ("Deployment", "CronJob"):
                pod = (
                    doc["spec"]["template"] if kind == "Deployment" else doc["spec"]["jobTemplate"]["spec"]["template"]
                )
                for c in pod["spec"]["containers"]:
                    c["image"] = (
                        "ghcr.io/desalvo/packsphere:"
                        + ((Path(__file__).resolve().parents[1] / "VERSION").read_text().strip())
                        + "-r"
                        + ((Path(__file__).resolve().parents[1] / "REVISION").read_text().strip())
                    )
            filename = f"{kind.lower()}-{name}.yaml" if kind != "Namespace" else "namespace.yaml"
            (kdir / filename).write_text(yaml.safe_dump(doc, sort_keys=False))
            resources.append(filename)
        # Secret is isolated from non-sensitive resources; the kustomization references it.
        # Never include a second Namespace document inside the secret file.
        secdoc = list(yaml.safe_load_all(secret))[-1]
        secdoc["metadata"]["namespace"] = namespace
        atomic_private(kdir / "bootstrap-secret.yaml", yaml.safe_dump(secdoc, sort_keys=False))
        resources.append("bootstrap-secret.yaml")
        (kdir / "kustomization.yaml").write_text(
            yaml.safe_dump(
                {
                    "apiVersion": "kustomize.config.k8s.io/v1beta1",
                    "kind": "Kustomization",
                    "namespace": namespace,
                    "resources": resources,
                },
                sort_keys=False,
            )
        )
        # Keep an aggregate for compatibility and for the original wizard consumers.
        (output / "deployment.yaml").write_text(
            "---\n".join((kdir / r).read_text() for r in resources if r != "bootstrap-secret.yaml")
        )
        if backend == "s3":
            print("Configure S3 IAM credentials or workload identity on the workload separately.")
        command = ["kubectl", "apply", "-k", "k8s/"]
        print(f"Wrote granular Kustomize resources in {kdir}; bootstrap-secret.yaml is private.")
        print("External PostgreSQL must be configured independently before applying Kubernetes resources.")
        print("Start: cd", output, "&&", " ".join(command))
    else:
        atomic_private(
            output / "packsphere.env",
            "".join(envline("PACKSPHERE_" + k, v) if not k.startswith("PACKSPHERE_") else envline(k, v) for k, v in [])
            + env,
        )
        unit = """[Unit]\nDescription=PackSphere artifact registry\nAfter=network-online.target\nWants=network-online.target\n[Service]\nType=simple\nUser=packsphere\nGroup=packsphere\nEnvironmentFile=/etc/packsphere/packsphere.env\nExecStart=/usr/bin/packsphere\nRestart=on-failure\nNoNewPrivileges=true\nProtectSystem=strict\nProtectHome=true\nReadWritePaths=/var/lib/packsphere\n[Install]\nWantedBy=multi-user.target\n"""
        (output / "packsphere.service").write_text(unit)
        print(
            "Native systemd unit generated. Install env at /etc/packsphere/packsphere.env (0600), create system user, install DEB/RPM and enable service."
        )
    if args.apply:
        if mode == "native":
            ap.error("Native installation requires root setup; no automated --apply")
        if mode == "kubernetes":
            if not host:
                print("No ingress configured; use kubectl port-forward to access service")
        executable = shutil.which(command[0])
        if not executable or not os.path.isabs(executable):
            ap.error(f"Required deployment tool unavailable: {command[0]}")
        subprocess.run(  # noqa: S603 - resolved docker, podman or kubectl with a fixed argument list
            [executable, *command[1:]], cwd=output, check=True
        )
    else:
        print("Configuration generated. No deployment was started (--apply to execute).")
    print("IMPORTANT: Keep .env and bootstrap-secret.yaml private; rotate initial admin password after first login.")


if __name__ == "__main__":
    main()
