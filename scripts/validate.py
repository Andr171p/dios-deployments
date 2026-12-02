"""Validate DIOS Deployments v1 contract (layout, values, helm render)."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[1]
CHART = ROOT / "charts" / "dios-service"
ENVIRONMENTS = ROOT / "environments"
SERVICES_FILE = ROOT / "services.yaml"
REQUIRED_FILES = ("values.yaml", "release.yaml", "secrets.yaml")
DIGEST_RE = re.compile(r"^sha256:[a-f0-9]{64}$")
COMMIT_RE = re.compile(r"^[a-f0-9]{40}$")
SECRETISH = re.compile(
    r"(PASSWORD|SECRET|TOKEN|API_KEY|ACCESS_KEY|PRIVATE_KEY|CREDENTIAL)",
    re.IGNORECASE,
)


class ValidationError(Exception):
    pass


def load_yaml(path: Path) -> Any:
    with path.open(encoding="utf-8") as handle:
        return yaml.safe_load(handle)


def load_registry() -> dict[str, Any]:
    data = load_yaml(SERVICES_FILE)
    services = data.get("services")
    if not isinstance(services, dict) or not services:
        raise ValidationError("services.yaml must declare services")
    return services


def iter_apps() -> list[tuple[str, str, Path]]:
    apps: list[tuple[str, str, Path]] = []
    for env_dir in sorted(ENVIRONMENTS.iterdir()):
        if not env_dir.is_dir():
            continue
        environment = env_dir.name
        if environment not in {"stage", "demo"}:
            continue
        for service_dir in sorted(env_dir.iterdir()):
            if not service_dir.is_dir():
                continue
            if service_dir.name in {"secrets"}:
                continue
            # Skip non-service dirs such as promotion metadata files living beside services.
            if not (service_dir / "values.yaml").exists() and not any(
                (service_dir / name).exists() for name in REQUIRED_FILES
            ):
                continue
            apps.append((environment, service_dir.name, service_dir))
    return apps


def require_files(service_dir: Path) -> None:
    missing = [name for name in REQUIRED_FILES if not (service_dir / name).exists()]
    if missing:
        raise ValidationError(f"{service_dir}: missing {', '.join(missing)}")


def merged_values(service_dir: Path) -> dict[str, Any]:
    chart_defaults = load_yaml(CHART / "values.yaml") or {}
    if not isinstance(chart_defaults, dict):
        raise ValidationError("charts/dios-service/values.yaml must be a mapping")
    merged: dict[str, Any] = dict(chart_defaults)
    for name in REQUIRED_FILES:
        data = load_yaml(service_dir / name) or {}
        if not isinstance(data, dict):
            raise ValidationError(f"{service_dir / name}: expected mapping")
        merged = deep_merge(merged, data)
    return merged


def deep_merge(base: dict[str, Any], overlay: dict[str, Any]) -> dict[str, Any]:
    result = dict(base)
    for key, value in overlay.items():
        if key in result and isinstance(result[key], dict) and isinstance(value, dict):
            result[key] = deep_merge(result[key], value)
        else:
            result[key] = value
    return result


def validate_app(
    environment: str, service: str, service_dir: Path, registry: dict[str, Any]
) -> list[str]:
    warnings: list[str] = []
    require_files(service_dir)
    values = merged_values(service_dir)

    if service not in registry:
        raise ValidationError(f"{environment}/{service}: not registered in services.yaml")

    registered = registry[service]
    image_repo = values.get("image", {}).get("repository", "")
    expected_image = registered.get("imageRepository")
    if expected_image and image_repo != expected_image:
        raise ValidationError(
            f"{environment}/{service}: image.repository {image_repo!r} != {expected_image!r}"
        )

    digest = values.get("image", {}).get("digest", "")
    if digest and not DIGEST_RE.fullmatch(digest):
        raise ValidationError(f"{environment}/{service}: invalid image.digest")

    commit = str(values.get("release", {}).get("commit", "") or "")
    if commit and not COMMIT_RE.fullmatch(commit):
        raise ValidationError(f"{environment}/{service}: invalid release.commit")

    if environment == "stage" and not digest:
        raise ValidationError(f"{environment}/{service}: stage requires image.digest")

    config = values.get("config") or {}
    if not isinstance(config, dict):
        raise ValidationError(f"{environment}/{service}: config must be a mapping")
    for key in config:
        if SECRETISH.search(str(key)):
            raise ValidationError(
                f"{environment}/{service}: config key {key!r} looks like a secret; "
                "use sealedSecrets"
            )

    sealed = values.get("sealedSecrets") or {}
    if not isinstance(sealed, dict):
        raise ValidationError(f"{environment}/{service}: sealedSecrets must be a mapping")

    referenced: set[str] = set()
    workloads = values.get("workloads") or {}
    if not isinstance(workloads, dict) or not workloads:
        raise ValidationError(f"{environment}/{service}: workloads required")

    for name, workload in workloads.items():
        if not isinstance(workload, dict):
            raise ValidationError(f"{environment}/{service}: workload {name} must be a mapping")
        if "resources" not in workload and "resources" not in (values.get("defaults") or {}):
            raise ValidationError(f"{environment}/{service}: workload {name} missing resources")
        requests = (workload.get("resources") or {}).get("requests") or (
            (values.get("defaults") or {}).get("resources") or {}
        ).get("requests")
        if not requests:
            raise ValidationError(
                f"{environment}/{service}: workload {name} missing resource requests"
            )
        for secret_name in workload.get("secrets") or []:
            referenced.add(str(secret_name))

    migrations = values.get("migrations") or {}
    if migrations.get("enabled"):
        for secret_name in migrations.get("secrets") or []:
            referenced.add(str(secret_name))

    for secret_name in referenced:
        if secret_name not in sealed:
            raise ValidationError(
                f"{environment}/{service}: secret {secret_name!r} is referenced "
                "but missing in secrets.yaml"
            )
        encrypted = (sealed.get(secret_name) or {}).get("encryptedData") or {}
        if not encrypted:
            warnings.append(
                f"{environment}/{service}: sealedSecrets.{secret_name}.encryptedData is empty "
                "(run make seal before deploying)"
            )

    services = values.get("services") or {}
    for svc_name, svc in services.items():
        workload = (svc or {}).get("workload")
        if workload not in workloads:
            raise ValidationError(
                f"{environment}/{service}: service {svc_name} references "
                f"unknown workload {workload!r}"
            )

    ingress = values.get("ingress") or {}
    if ingress.get("enabled"):
        ingress_service = ingress.get("service")
        if ingress_service not in services:
            raise ValidationError(
                f"{environment}/{service}: ingress.service references "
                f"unknown service {ingress_service!r}"
            )
        if not ingress.get("host"):
            raise ValidationError(f"{environment}/{service}: ingress.host required")

    return warnings


def run_helm(args: list[str]) -> None:
    completed = subprocess.run(args, cwd=ROOT, check=False, capture_output=True, text=True)
    if completed.returncode != 0:
        raise ValidationError(completed.stderr or completed.stdout or "helm failed")


def helm_checks(service_dir: Path, *, lint: bool, template: bool) -> None:
    value_files = [service_dir / name for name in REQUIRED_FILES]
    common = ["-f", str(value_files[0]), "-f", str(value_files[1]), "-f", str(value_files[2])]
    if lint:
        run_helm(["helm", "lint", str(CHART), *common])
    if template:
        run_helm(
            [
                "helm",
                "template",
                service_dir.name,
                str(CHART),
                "--namespace",
                f"dios-{service_dir.parent.name}",
                *common,
            ]
        )


def validate_argocd() -> None:
    required = [
        ROOT / "argocd" / "projects" / "stage.yaml",
        ROOT / "argocd" / "projects" / "demo.yaml",
        ROOT / "argocd" / "applicationsets" / "stage.yaml",
        ROOT / "argocd" / "applicationsets" / "demo.yaml",
    ]
    for path in required:
        if not path.exists():
            raise ValidationError(f"missing {path.relative_to(ROOT)}")
        load_yaml(path)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--helm-lint", action="store_true", default=True)
    parser.add_argument("--no-helm-lint", action="store_false", dest="helm_lint")
    parser.add_argument("--helm-template", action="store_true", default=True)
    parser.add_argument("--no-helm-template", action="store_false", dest="helm_template")
    parser.add_argument("--strict-secrets", action="store_true")
    args = parser.parse_args(argv)

    errors: list[str] = []
    warnings: list[str] = []

    try:
        registry = load_registry()
        validate_argocd()
        apps = iter_apps()
        if not apps:
            raise ValidationError("no applications found under environments/")
        for environment, service, service_dir in apps:
            try:
                warnings.extend(validate_app(environment, service, service_dir, registry))
                if args.helm_lint or args.helm_template:
                    helm_checks(
                        service_dir,
                        lint=args.helm_lint,
                        template=args.helm_template,
                    )
            except ValidationError as exc:
                errors.append(str(exc))
    except ValidationError as exc:
        errors.append(str(exc))

    for warning in warnings:
        print(f"WARNING: {warning}", file=sys.stderr)
        if args.strict_secrets and "encryptedData is empty" in warning:
            errors.append(warning)

    if errors:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        return 1

    print(json.dumps({"apps": len(apps), "warnings": len(warnings)}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
