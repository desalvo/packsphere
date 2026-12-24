#!/usr/bin/env bash
# For disposable GitHub-hosted CI only. No existing Kubernetes context or host credentials.
set -euo pipefail
[[ "${GITHUB_ACTIONS:-}" == true && "${RUNNER_ENVIRONMENT:-}" == github-hosted ]]
umask 077
export NO_PROXY=127.0.0.1,localhost no_proxy=127.0.0.1,localhost
image="ghcr.io/desalvo/packsphere:$(cat VERSION)-r$(cat REVISION)"
work=$(mktemp -d)
export KUBECONFIG="$work/kubeconfig"
name="rc-$GITHUB_RUN_ID-$GITHUB_RUN_ATTEMPT"
forward=
cleanup() {
  set +e
  if [[ -n "$forward" ]]; then kill "$forward"; fi
  if [[ -s "$KUBECONFIG" ]]; then
    kubectl --context "kind-$name" -n packsphere get pods,pvc
    # Restrict failure diagnostics to exception classes and known fixed messages.
    kubectl --context "kind-$name" -n packsphere logs deployment/packsphere --tail=80 2>/dev/null |
      grep -Eo '^[A-Za-z0-9._]+(Error|Exception):|Read-only file system|Permission denied|Connection refused|No route to host|could not translate host name|invalid literal for int|address already in use' | sort -u
    kind delete cluster --name "$name"
  fi
  docker rm -f "$name-pg" "$name-docker" >/dev/null 2>&1
  sudo podman rm -f "$name-podman" >/dev/null 2>&1
  rm -rf "$work"
}
trap cleanup EXIT
export PACKSPHERE_BOOTSTRAP_PASSWORD="$(openssl rand -hex 24)"
export PACKSPHERE_JWT_SECRET="$(openssl rand -hex 32)"
printf 'PACKSPHERE_BOOTSTRAP_PASSWORD=%s\nPACKSPHERE_JWT_SECRET=%s\n' \
  "$PACKSPHERE_BOOTSTRAP_PASSWORD" "$PACKSPHERE_JWT_SECRET" > "$work/env"
# Both engines use the same local build. Never resolve a candidate tag from a registry.
docker image inspect "$image" --format '{{.Id}}' > "$work/image"
docker save "$image" | sudo podman load
for platform in docker podman; do
  engine=(docker)
  if [[ "$platform" == podman ]]; then engine=(sudo podman); fi
  "${engine[@]}" run --name "$name-$platform" --pull=never -d --env-file "$work/env" \
    -e PACKSPHERE_DATABASE_URL=sqlite:////var/lib/packsphere/app.db \
    -p 127.0.0.1:18080:8000 "$image"
  python3 -O tests/lab/runtime_probe.py 18080 seed
  "${engine[@]}" restart "$name-$platform"
  python3 -O tests/lab/runtime_probe.py 18080 recover
  "${engine[@]}" rm -f "$name-$platform"
done
kind create cluster --name "$name" --wait 120s --kubeconfig "$KUBECONFIG"
[[ "$(kubectl config current-context)" == "kind-$name" ]]
kind load docker-image "$image" --name "$name"
export POSTGRES_PASSWORD="$(openssl rand -hex 24)"
docker run -d --name "$name-pg" --network kind -e POSTGRES_PASSWORD -e POSTGRES_DB=lab postgres:16
pg=$(docker inspect -f '{{.NetworkSettings.Networks.kind.IPAddress}}' "$name-pg")
[[ "$pg" =~ ^[0-9.]+$ ]]
for i in {1..60}; do
  if docker exec "$name-pg" pg_isready -h 127.0.0.1 -U postgres -d lab; then break; fi
  sleep 1
done
printf 'PACKSPHERE_DATABASE_URL=postgresql+psycopg://postgres:%s@%s/lab\nPACKSPHERE_RECOVERY_WRITER_FENCING_RESOURCE=%s\n' \
  "$POSTGRES_PASSWORD" "$pg" "$name" >> "$work/env"
# Initialize the schema before launching queue workers.
docker run --rm --network kind --env-file "$work/env" "$image" python -c \
  'from packsphere.db import Base,make_engine; from packsphere.config import Settings; Base.metadata.create_all(make_engine(Settings()))'
kubectl create namespace packsphere
kubectl -n packsphere create secret generic packsphere-env --from-env-file="$work/env"
# Force a Service-first startup even on a new cluster, as in an existing namespace.
kubectl -n packsphere create service clusterip packsphere --tcp=80:8000
kubectl apply -f deploy/kubernetes.yaml
for file in deploy/*-cronjob.yaml; do kubectl apply --dry-run=server -f "$file" >/dev/null; done
k=(kubectl -n packsphere)
for deployment in packsphere packsphere-worker packsphere-queue; do
  "${k[@]}" rollout status deployment/"$deployment" --timeout=150s
done
probe() {
  "${k[@]}" port-forward service/packsphere 18081:80 > "$work/forward" 2>&1 &
  forward=$!
  python3 -O tests/lab/runtime_probe.py 18081 "$1"
  kill "$forward"
  wait "$forward" || true
  forward=
}
uid() { "${k[@]}" get pod -l app=packsphere -o jsonpath='{.items[0].metadata.uid}'; }
"${k[@]}" exec deployment/packsphere -- python -c 'import os,sys; sys.exit(os.environ.get("PACKSPHERE_PORT") != "8000")'
old=$(uid)
probe seed
"${k[@]}" rollout restart deployment/packsphere
"${k[@]}" rollout status deployment/packsphere --timeout=150s
new=$(uid)
[[ -n "$old" && -n "$new" && "$old" != "$new" ]]
probe recover
python3 - "$work/image" "$RUNNER_TEMP/runtime.json" <<'PY'
import os, json, pathlib, sys
pathlib.Path(sys.argv[2]).write_text(json.dumps(dict(
    source_sha=os.environ["GITHUB_SHA"], run_id=os.environ["GITHUB_RUN_ID"],
    image_id=pathlib.Path(sys.argv[1]).read_text().strip(),
    restarts=["docker", "podman", "kind-postgres-pvc"], private_read_bytes=18, range_bytes=4,
), indent=2) + "\n")
PY
