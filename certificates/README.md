# Sealed Secrets certificates

Public sealing certificates for each cluster live here and are committed to Git.

| File | Cluster |
| --- | --- |
| `internal.pem` | Internal K3s (`dios-stage`, `dios-demo`) |

On the internal cluster the controller is installed by `dios-infra` Ansible bootstrap as
`sealed-secrets-controller` in `kube-system` (bitnami install.yaml). Fetch the public key:

```bash
kubeseal --fetch-cert \
  --controller-name sealed-secrets-controller \
  --controller-namespace kube-system \
  > certificates/internal.pem
```

Private sealing keys stay in the cluster and in the protected backup described by `dios-infra`
recovery docs. Do not commit private keys.

`.gitignore` allows only `certificates/*.pem`.
