#!/usr/bin/env bash
# Prepare local env files for sealing Media Stage secrets.
# Run on a machine with kubeseal + cluster access. Do NOT commit the env files.
set -euo pipefail

OUT_DIR="${1:-$HOME/.config/dios}"
mkdir -p "$OUT_DIR"

: "${POSTGRES_APP_PASSWORD:?set POSTGRES_APP_PASSWORD from role-stage-media-app}"
: "${POSTGRES_MIGRATOR_PASSWORD:?set POSTGRES_MIGRATOR_PASSWORD from role-stage-media-migrator}"
: "${YANDEX_CLOUD_ACCESS_KEY_ID:?set YANDEX_CLOUD_ACCESS_KEY_ID}"
: "${YANDEX_CLOUD_SECRET_ACCESS_KEY:?set YANDEX_CLOUD_SECRET_ACCESS_KEY}"

cat >"$OUT_DIR/media.stage.runtime.env" <<EOF
POSTGRES_USERNAME=stage_media_app
POSTGRES_PASSWORD=${POSTGRES_APP_PASSWORD}
EOF

cat >"$OUT_DIR/media.stage.migrator.env" <<EOF
POSTGRES_USERNAME=stage_media_migrator
POSTGRES_PASSWORD=${POSTGRES_MIGRATOR_PASSWORD}
EOF

cat >"$OUT_DIR/media.stage.storage.env" <<EOF
S3_ACCESS_KEY=${YANDEX_CLOUD_ACCESS_KEY_ID}
S3_SECRET_KEY=${YANDEX_CLOUD_SECRET_ACCESS_KEY}
EOF

chmod 600 "$OUT_DIR"/media.stage.*.env
echo "Wrote env files under $OUT_DIR"
echo "Next:"
echo "  kubeseal --fetch-cert --controller-name sealed-secrets-controller --controller-namespace kube-system > certificates/internal.pem"
echo "  make seal ENV=stage SERVICE=media SECRET=media-runtime-secrets FILE=$OUT_DIR/media.stage.runtime.env"
echo "  make seal ENV=stage SERVICE=media SECRET=media-migration-secrets FILE=$OUT_DIR/media.stage.migrator.env"
echo "  make seal ENV=stage SERVICE=media SECRET=media-storage-secrets FILE=$OUT_DIR/media.stage.storage.env"
