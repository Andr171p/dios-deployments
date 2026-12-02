# Secrets management

- Controller and sealing keys: `dios-infra`
- Application secrets: this repository (`secrets.yaml`)
- Scope: **strict** (name + namespace)
- Stage and Demo credentials are distinct; never copy sealed blobs between environments

## Seal workflow

1. Keep plaintext only in a local env file outside Git.
2. Run `scripts/seal.py` / `make seal`.
3. Commit the updated `secrets.yaml`.
4. Argo renders `SealedSecret`; controller creates `Secret`; pods mount via `envFrom`.

Checksum annotations on Pod templates force rollout when sealed values change. Reloader is not used in v1.

## Postgres password duplication

The same plaintext role password is sealed twice:

- once for `dios-infra` (platform-data role secret)
- once for `dios-deployments` (app namespace secret)

Ciphertexts differ because names/namespaces differ. Coordinate rotation manually: create a new role, switch the app, revoke the old role.
