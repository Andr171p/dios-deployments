# First cluster hookup

1. Confirm `dios-infra` provides namespaces `dios-stage` / `dios-demo`, Sealed Secrets,
   Postgres roles/DB for Media, Temporal namespace, ClamAV, and Traefik on **80/443**
   (one-shot Traefik snippet in [ADDRESSING.md](ADDRESSING.md) if still on 30080/30443).
2. Set node IP once in [`environments/stage/defaults.yaml`](../environments/stage/defaults.yaml)
   and [`environments/demo/defaults.yaml`](../environments/demo/defaults.yaml)
   (`global.baseDomain: stage.<ip>.sslip.io` / `demo.<ip>.sslip.io`).
3. Export the sealing certificate into `certificates/internal.pem`
   (`sealed-secrets-controller` / `kube-system` — see `certificates/README.md`).
4. Seal Media secrets into `environments/stage/media/secrets.yaml`
   (runtime DB creds, storage keys, migrator role; `SRV_IAM_BASE_URL` is already in values).
5. Confirm worker pods keep label `dios.internal/role=media-ingestion-worker` (ClamAV NP).
6. Merge this repository to `main`.
7. Sync `dios-deployments-bootstrap` from `dios-infra` so AppProjects and ApplicationSets exist.
8. Confirm Application `stage-media` appears and syncs.
9. Open **http://media.stage.\<ip\>.sslip.io/docs** from the LAN (no hosts file).
10. Fill `S3_ENDPOINT_URL` / public CDN URL in values once object storage is published.
11. **After the stand is usable**, enable Media promote: pin
   `Andr171p/dios-ci/.github/workflows/promote-artifact.yml@f1423d6fbfd28f0d7336c61efc930690afb8d2a8`
   and set repository secret `DEPLOYMENT_TOKEN` (see `dio.media.srv` CI).
