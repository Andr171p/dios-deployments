#!/usr/bin/env bash
set -euo pipefail
chart=charts/dios-service
for env in stage demo; do
  values=(-f environments/media.yml -f "environments/$env/media.yml" -f "environments/$env/release.json")
  helm lint "$chart" "${values[@]}"
  helm template media "$chart" "${values[@]}" >/dev/null
  kubectl kustomize "environments/$env/secrets" | python3 scripts/check-seals.py "dios-$env"
done
# Exercise the Demo workload branch before its first approved release.
helm template media "$chart" -f environments/media.yml -f environments/demo/media.yml -f environments/stage/release.json >/dev/null
kubectl kustomize clusters/internal/bootstrap >/dev/null
python3 -m unittest discover -s tests -v
