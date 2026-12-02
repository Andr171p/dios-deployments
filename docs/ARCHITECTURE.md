# DIOS Deployments v1

Pull-based GitOps delivery for DIOS products. CI publishes immutable digests to GHCR; this repository owns Helm values, release identity, sealed secrets, and Argo CD discovery.

## Repository boundaries

| Repository | Responsibility |
| --- | --- |
| Product repos (`dio.media.srv`, …) | Source, Dockerfile, tests, Alembic, settings contract |
| `dios-ci` | Quality gates, image publish, `artifact-published` dispatch |
| `dios-infra` | Cluster, shared data plane, Sealed Secrets controller, namespaces, provisioning |
| `dios-deployments` | Application Helm chart, env values, releases, sealed app secrets, ApplicationSets |

Each Kubernetes object has exactly one GitOps owner. PostgreSQL Cluster belongs to `dios-infra`; Media Deployments belong here.

## Delivery flow

```text
merge to main (product)
  -> dios-ci quality + publish
  -> repository_dispatch artifact-published
  -> promote-stage.yml updates environments/stage/<service>/release.yaml
  -> Argo CD ApplicationSet reconciles charts/dios-service
  -> Sync waves: config/secrets (-2) -> migrate (-1) -> workloads (0) -> smoke (+1)
```

Demo is a controlled copy of a Stage `release.yaml` via `promote-release.yml`. Rollback is a Git revert/PR that restores a previous digest and can pause automatic promotion.

## Layout

- `charts/dios-service` — universal application chart
- `environments/<env>/<service>/{values,release,secrets}.yaml` — three-file contract
- `argocd/` — AppProjects + ApplicationSets (bootstrapped once from `dios-infra`)
- `certificates/internal.pem` — public sealing cert for the internal cluster
- `scripts/` — `validate.py`, `seal.py`, `promote.py`

## Media reference wiring

Endpoints are copied from the infrastructure contract into `values.yaml` (no cross-repo imports):

- Postgres: `postgres-shared-rw.platform-data.svc.cluster.local:5432` / DB `stage_media`
- Temporal: `temporal-frontend.platform-workflows.svc.cluster.local:7233` / NS `stage-media`
- ClamAV: `clamav.platform-security-stage.svc.cluster.local:3310`
- OTLP HTTP: `http://alloy.observability.svc.cluster.local:4318`

Media workloads match the product entrypoints: API (image CMD), `python -m src.bootstrap.workers`, `python -m src.bootstrap.outbox`.
