# DIOS Deployments

GitOps application delivery for DIOS products (Helm + Argo CD ApplicationSets + Sealed Secrets).

## Quick start

```bash
uv sync --group dev
make validate
```

Media Stage lives in `environments/stage/media/` as three files: `values.yaml`, `release.yaml`, `secrets.yaml`.

## Docs

- [Architecture](docs/ARCHITECTURE.md)
- [Internal addressing (sslip.io)](docs/ADDRESSING.md)
- [Deployment contract](docs/DEPLOYMENT_CONTRACT.md)
- [Service onboarding](docs/SERVICE_ONBOARDING.md)
- [Secrets](docs/SECRETS_MANAGEMENT.md)
- [Runbook](docs/RUNBOOK.md)
- [First hookup](docs/ONBOARDING.md)

## v1 stack

CI (`dios-ci`) → GHCR digests → promotion PR → Argo CD → internal K3s. No Vault, External Secrets, Image Updater, or Reloader.
