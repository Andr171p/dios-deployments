# Internal addressing (sslip.io)

Temporary DNS for the training / internal VM. No corporate DNS or hosts file required
if the corporate network allows resolving `*.sslip.io`.

## Convention

```text
{service}.{environment}.{node-ip}.sslip.io
```

Example (node `10.1.50.109`):

| URL | Env |
| --- | --- |
| http://media.stage.10.1.50.109.sslip.io:30080/docs | Stage Media Swagger |
| http://media.demo.10.1.50.109.sslip.io:30080 | Demo Media |
| http://argocd.ops.10.1.50.109.sslip.io:30080 | Argo CD UI (`dios-infra`) |

Ops panels (`argocd.ops.…`) live in `dios-infra`, not product charts.

**Port `:30080`:** host Apache (`httpd`) currently owns `:80`, so Traefik ServiceLB
stays `EXTERNAL-IP <pending>` and traffic uses the Traefik NodePort. Drop `:30080`
from URLs only after `:80` is free and Traefik has an EXTERNAL-IP.

## Where to change the IP

Only in environment defaults:

- [`environments/stage/defaults.yaml`](../environments/stage/defaults.yaml) → `global.baseDomain`
- [`environments/demo/defaults.yaml`](../environments/demo/defaults.yaml) → `global.baseDomain`

Product `values.yaml` sets `ingress.subdomain` only (e.g. `media`).

## Traefik ports

Traefik should listen on **80/443** on the node (K3s ServiceLB). One-shot on the VM
(if still on NodePort 30080/30443):

```bash
sudo tee /var/lib/rancher/k3s/server/manifests/traefik-config.yaml >/dev/null <<'EOF'
apiVersion: helm.cattle.io/v1
kind: HelmChartConfig
metadata:
  name: traefik
  namespace: kube-system
spec:
  valuesContent: |-
    providers:
      kubernetesIngress:
        publishedService:
          enabled: false
    additionalArguments:
      - "--providers.kubernetesingress.ingressendpoint.ip=10.1.50.109"
    service:
      type: LoadBalancer
    ports:
      web:
        exposedPort: 80
      websecure:
        exposedPort: 443
EOF
sudo k3s kubectl -n kube-system get svc traefik
# expect EXTERNAL-IP 10.1.50.109 and ports 80/443
```

Permanent source of truth: `dios-infra` Ansible k3s `traefik-config.yaml.j2`.

## TLS

Defaults ship with `ingress.tls.enabled: false` (HTTP smoke). To enable HTTPS with the
cluster CA, set in defaults:

```yaml
ingress:
  tls:
    enabled: true
    clusterIssuer: dios-internal-ca
```

Browsers will warn until `dios-internal-ca` is trusted (see `dios-infra`
`recovery/runbooks/internal-tls-trust.md`). Later: replace `baseDomain` with a real
corporate domain; chart/ApplicationSets stay the same.

## Preconditions

1. From a corp PC: `Resolve-DnsName media.stage.10.1.50.109.sslip.io` → `10.1.50.109`
2. `Test-NetConnection 10.1.50.109 -Port 80`
3. If DNS fails (rebinding protection), ask IT for an exception or fall back to corp DNS.
