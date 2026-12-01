#!/usr/bin/env bash
# API-only K3s. No host ports, kubeconfig or privileged container.
set -euo pipefail
image=rancher/k3s@sha256:21ea6e0fac4e3930c2ce8aa40ddd41a8b18cb3e9a0222c030dc005e7e88c4332
cid=$(docker run -d "$image" server --disable-agent --egress-selector-mode=disabled \
  --disable=traefik,servicelb,coredns,metrics-server,local-storage --disable-network-policy)
trap 'docker rm -fv "$cid" >/dev/null' EXIT
k=(docker exec -i "$cid" kubectl)
for _ in {1..45}; do
  if "${k[@]}" --request-timeout=3s get namespace default -o name >/dev/null 2>&1; then break; fi
  sleep 2
done
"${k[@]}" --request-timeout=5s get namespace default -o name
argo="$RUNNER_TEMP/argo.yaml"
curl -fsSLo "$argo" https://raw.githubusercontent.com/argoproj/argo-cd/v3.6.3/manifests/install.yaml
echo "22b404352546b3bd000cd8354de793e8ca748fc8f3b2798cefe397dc4cafef27  $argo" | sha256sum -c -
python3 - "$argo" <<'PY' | "${k[@]}" apply --server-side -f -
import sys, yaml
docs = [doc for doc in yaml.safe_load_all(open(sys.argv[1])) if doc and doc["kind"] == "CustomResourceDefinition"]
print(yaml.safe_dump_all(docs))
PY
"${k[@]}" wait --for=condition=Established crd/applications.argoproj.io crd/applicationsets.argoproj.io crd/appprojects.argoproj.io --timeout=90s
"${k[@]}" create namespace argocd
kubectl kustomize clusters/internal/bootstrap | "${k[@]}" apply --dry-run=server --validate=strict -f -
for env in stage demo; do
  "${k[@]}" create namespace "dios-$env"
  helm template media charts/dios-service -f environments/media.yml -f "environments/$env/media.yml" -f environments/stage/release.json |
    "${k[@]}" -n "dios-$env" apply --dry-run=server --validate=strict -f -
done
