#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
env_name=${1:?stage or demo}
case "$env_name" in stage|demo) ;; *) echo "Invalid persistent environment" >&2; exit 1 ;; esac
input=${2:?path to private env file}
cert=${3:?path to the controller public certificate}
namespace="dios-$env_name"
python3 - "$input" <<'PY'
from pathlib import Path
import sys
def env(path):
    rows = (line.split("=", 1) for line in Path(path).read_text().splitlines() if line and not line.startswith("#"))
    return dict(rows)
values = env(sys.argv[1])
missing = [key for key in env("environments/media.env.example") if not values.get(key, "").strip()]
if missing:
    sys.exit("Fill required fields: " + ", ".join(missing))
PY
target="environments/$env_name/secrets"
tmp=$(mktemp "$target/.sealed.XXXXXX")
trap 'rm -f "$tmp"' EXIT
kubectl create secret generic media-runtime --namespace "$namespace" --from-env-file="$input" --dry-run=client -o json |
  kubeseal --cert "$cert" --scope strict --format json |
  python3 -c 'import json,sys; o=json.load(sys.stdin); o["metadata"].setdefault("annotations",{})["argocd.argoproj.io/sync-wave"]="-3"; print(json.dumps(o,indent=2))' > "$tmp"
mv "$tmp" "$target/media-runtime.json"
echo "Add media-runtime.json to $target/kustomization.yaml resources and review the encrypted change."
