# First cluster hookup

1. Confirm `dios-infra` provides namespaces `dios-stage` / `dios-demo`, Sealed Secrets, Postgres roles/DB for Media, Temporal namespace, ClamAV, and observability.
2. Export the sealing certificate into `certificates/internal.pem`
   (`sealed-secrets-controller` / `kube-system` — see `certificates/README.md`).
3. Seal Media secrets into `environments/stage/media/secrets.yaml`
   (runtime DB creds, storage keys, migrator role; `SRV_IAM_BASE_URL` is already in values).
4. Confirm worker pods keep label `dios.internal/role=media-ingestion-worker` (ClamAV NP).
5. Merge this repository to `main`.
6. Sync `dios-deployments-bootstrap` from `dios-infra` so AppProjects and ApplicationSets exist.
7. Confirm Application `stage-media` appears and syncs.
8. Fill `S3_ENDPOINT_URL` / public CDN URL in values once object storage is published.
9. After merging `dios-ci` `promote-artifact.yml`, pin Media CI to that commit SHA and set `DEPLOYMENT_TOKEN`.
