#!/usr/bin/env bash
set -euo pipefail
dir=$(mktemp -d)
trap 'rm -rf "$dir"' EXIT
cd "$dir"
curl -fsSLo helm.tgz https://get.helm.sh/helm-v3.22.1-linux-amd64.tar.gz
echo '896cf63684a42a723d61c980369d6e588330927deb13676ca0d85006dd6da0ea  helm.tgz' | sha256sum -c -
tar -xzf helm.tgz linux-amd64/helm
install -m 755 linux-amd64/helm "$RUNNER_TEMP/helm"
echo "$RUNNER_TEMP" >> "$GITHUB_PATH"
