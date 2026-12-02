# Runbook

## Validate locally

```bash
uv sync --group dev
make validate
```

## Pause automatic Stage promotion

Set `environments/stage/promotion.yaml`:

```yaml
automatic: false
```

## Promote Demo

Actions → **Promote Demo Release** → choose service. Creates a PR that copies Stage `release.yaml` into Demo.

## Rollback Stage

Actions → **Rollback Stage** with previous digest + commit. Prefer pausing automatic promotion so the next CI candidate does not immediately redeploy the bad version.

Database migrations and credentials are not reverted by application rollback.

## Seal secrets

```bash
make seal ENV=stage SERVICE=media SECRET=media-runtime-secrets FILE=~/.config/dios/media.stage.runtime.env
```

Requires `kubeseal` and `certificates/internal.pem`.

## First Argo bootstrap

`dios-infra` must sync Application `dios-deployments-bootstrap` that points at this repo’s `argocd/` directory. After that, ApplicationSets discover services automatically.
