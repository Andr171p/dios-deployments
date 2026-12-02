# Service onboarding

Example: Media.

1. Product is ready (Dockerfile, probes, logging/OTLP, Alembic, CI publish).
2. Publish the first image with `dios-ci` and note the digest.
3. Provision infra resources in `dios-infra` (DB/roles, Temporal namespace, bucket, network access). Wait until they exist.
4. Fetch `certificates/internal.pem` and seal credentials:

```bash
make seal ENV=stage SERVICE=media SECRET=media-runtime-secrets FILE=~/.config/dios/media.stage.runtime.env
make seal ENV=stage SERVICE=media SECRET=media-storage-secrets FILE=~/.config/dios/media.stage.storage.env
make seal ENV=stage SERVICE=media SECRET=media-migration-secrets FILE=~/.config/dios/media.stage.migrator.env
```

5. Add `environments/stage/<service>/{values,release,secrets}.yaml` and register the service in `services.yaml`.
6. Merge to `main`. ApplicationSet creates `stage-<service>` and Argo syncs.
7. Verify readiness, smoke job, logs/traces.
8. Enable automatic promotion by ensuring product CI calls `dios-ci` `promote-artifact.yml` on main.

Do not expect a new GHCR image alone to create an unknown application. Onboarding is an explicit Git change in this repository.
