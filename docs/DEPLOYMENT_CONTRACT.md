# Deployment contract

## Three files per service

| File | Owner | Purpose |
| --- | --- | --- |
| `values.yaml` | humans | Workloads, config, ingress, migrations, probes |
| `release.yaml` | promotion bot | Image digest + CI identity |
| `secrets.yaml` | humans via `seal.py` | Sealed Secrets encryptedData only |

Shared env settings live in `environments/<env>/defaults.yaml` (`global.baseDomain`,
default Ingress TLS). ApplicationSets merge defaults before the three service files.
Ingress hostname = `ingress.host` **or** `{ingress.subdomain}.{global.baseDomain}`.

Promotion may change only `release.yaml`.

## Chart API (`charts/dios-service`)

- One Helm release == one product in one environment.
- All workloads share one image digest.
- ConfigMap is built from `config`.
- SealedSecrets are rendered from `sealedSecrets.<name>.encryptedData` with **strict** scope and literal Secret names.
- Deployments restart on `checksum/config` and `checksum/secrets` annotation changes.
- Migration Job uses Argo `Sync` hook, wave `-1`, `BeforeHookCreation,HookSucceeded`.
- Smoke Job uses `PostSync` hook.

## Media environment variables

Non-secret values go to ConfigMap. Credentials go to sealed secrets.

Runtime / storage secrets typically include:

- `POSTGRES_USERNAME`, `POSTGRES_PASSWORD`
- `S3_ACCESS_KEY`, `S3_SECRET_KEY`
- optional IAM / CDN secrets when required by the product

Migrator uses a dedicated secret (`media-migration-secrets`) with migrator DB credentials.

Use product names from `.env.example` (`POSTGRES_DB`, `POSTGRES_USERNAME`, `S3_*`), not the infra ConfigMap aliases (`POSTGRES_DATABASE`, `OBJECT_STORAGE_*`).

Media Temporal workers that talk to ClamAV must set pod label `dios.internal/role: media-ingestion-worker` so the scanner NetworkPolicy in `dios-infra` allows ingress from `dios-stage` / `dios-demo`.

## Validation

`scripts/validate.py` enforces:

- required three files
- registry image repository match
- digest/commit formats
- no secret-like keys in `config`
- secret references exist in `secrets.yaml`
- service/ingress graph integrity
- `helm lint` + `helm template` for every registered app
