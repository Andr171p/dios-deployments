"""Seal application secrets into environments/<env>/<service>/secrets.yaml."""

from __future__ import annotations

import argparse
import subprocess
import tempfile
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
CERTIFICATES = {
    "stage": ROOT / "certificates" / "internal.pem",
    "demo": ROOT / "certificates" / "internal.pem",
}
NAMESPACES = {
    "stage": "dios-stage",
    "demo": "dios-demo",
}


def parse_env_file(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if "=" not in line:
            raise SystemExit(f"Invalid env line in {path}: {raw!r}")
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip()
    if not values:
        raise SystemExit(f"No values found in {path}")
    return values


def build_secret_manifest(*, name: str, namespace: str, data: dict[str, str]) -> str:
    # kubectl + kubeseal expect stringData for plaintext sealing input.
    manifest = {
        "apiVersion": "v1",
        "kind": "Secret",
        "metadata": {"name": name, "namespace": namespace},
        "type": "Opaque",
        "stringData": data,
    }
    return yaml.safe_dump(manifest, sort_keys=False)


def seal_secret(
    *,
    manifest: str,
    certificate: Path,
    namespace: str,
    name: str,
) -> dict[str, str]:
    if not certificate.exists():
        raise SystemExit(
            f"Missing certificate {certificate}. See certificates/README.md "
            "(kubeseal --controller-name sealed-secrets-controller "
            "--controller-namespace kube-system --fetch-cert)."
        )
    with tempfile.NamedTemporaryFile("w", suffix=".yaml", delete=False, encoding="utf-8") as handle:
        handle.write(manifest)
        secret_path = Path(handle.name)
    try:
        completed = subprocess.run(
            [
                "kubeseal",
                "--cert",
                str(certificate),
                "--format",
                "yaml",
                "--scope",
                "strict",
                "--namespace",
                namespace,
                "--name",
                name,
                "--secret-file",
                str(secret_path),
            ],
            check=False,
            capture_output=True,
            text=True,
        )
    finally:
        secret_path.unlink(missing_ok=True)

    if completed.returncode != 0:
        raise SystemExit(completed.stderr or completed.stdout or "kubeseal failed")

    sealed = yaml.safe_load(completed.stdout)
    encrypted = (sealed or {}).get("spec", {}).get("encryptedData")
    if not isinstance(encrypted, dict) or not encrypted:
        raise SystemExit("kubeseal returned no encryptedData")
    return {str(key): str(value) for key, value in encrypted.items()}


def update_secrets_yaml(path: Path, secret_name: str, encrypted_data: dict[str, str]) -> None:
    current = {}
    if path.exists():
        loaded = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        if not isinstance(loaded, dict):
            raise SystemExit(f"{path} must contain a mapping")
        current = loaded

    sealed = current.setdefault("sealedSecrets", {})
    if not isinstance(sealed, dict):
        raise SystemExit("sealedSecrets must be a mapping")
    sealed[secret_name] = {"encryptedData": encrypted_data}

    rendered = yaml.safe_dump(current, sort_keys=False)
    tmp = path.with_suffix(".yaml.tmp")
    tmp.write_text(rendered, encoding="utf-8")
    tmp.replace(path)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--environment", required=True, choices=sorted(NAMESPACES))
    parser.add_argument("--service", required=True)
    parser.add_argument("--secret", required=True)
    parser.add_argument("--env-file", type=Path, required=True)
    args = parser.parse_args(argv)

    namespace = NAMESPACES[args.environment]
    certificate = CERTIFICATES[args.environment]
    service_dir = ROOT / "environments" / args.environment / args.service
    secrets_path = service_dir / "secrets.yaml"
    if not service_dir.is_dir():
        raise SystemExit(f"Unknown service path: {service_dir}")

    data = parse_env_file(args.env_file)
    manifest = build_secret_manifest(name=args.secret, namespace=namespace, data=data)
    encrypted = seal_secret(
        manifest=manifest,
        certificate=certificate,
        namespace=namespace,
        name=args.secret,
    )
    update_secrets_yaml(secrets_path, args.secret, encrypted)
    print(f"Updated {secrets_path.relative_to(ROOT)} :: {args.secret} ({len(encrypted)} keys)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
