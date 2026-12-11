"""Promote a verified GHCR digest into environments/stage/<service>/release.yaml."""

from __future__ import annotations

import argparse
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any, cast

import yaml

ROOT = Path(__file__).resolve().parents[1]
SERVICES_FILE = ROOT / "services.yaml"
STAGE_PROMOTION = ROOT / "environments" / "stage" / "promotion.yaml"
DIGEST_RE = re.compile(r"^sha256:[a-f0-9]{64}$")
COMMIT_RE = re.compile(r"^[a-f0-9]{40}$")
MANIFEST_ACCEPT = (
    "application/vnd.docker.distribution.manifest.v2+json, "
    "application/vnd.oci.image.manifest.v1+json, "
    "application/vnd.oci.image.index.v1+json"
)


@dataclass(frozen=True, slots=True)
class ArtifactPublished:
    service: str
    repository: str
    digest: str
    source_commit: str
    ci_run_id: int
    ci_run_attempt: int
    version: str = ""
    images: dict[str, str] | None = None


class RegistryRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):  # type: ignore[no-untyped-def]
        redirected = super().redirect_request(req, fp, code, msg, headers, newurl)
        if redirected is None:
            return None
        old_host = urllib.parse.urlsplit(req.full_url).netloc
        new_host = urllib.parse.urlsplit(newurl).netloc
        if old_host != new_host:
            redirected.remove_header("Authorization")
        return redirected


def request(url: str, headers: dict[str, str]) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "dios-deployments-promote", **headers})
    with urllib.request.build_opener(RegistryRedirect()).open(req, timeout=45) as response:
        return cast(bytes, response.read())


def github_api(path: str) -> dict[str, Any]:
    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    payload = json.loads(request(f"https://api.github.com{path}", headers))
    return cast(dict[str, Any], payload)


def load_registry() -> dict[str, Any]:
    data = yaml.safe_load(SERVICES_FILE.read_text(encoding="utf-8"))
    return cast(dict[str, Any], data["services"])


def promotion_enabled() -> bool:
    if not STAGE_PROMOTION.exists():
        return True
    data = yaml.safe_load(STAGE_PROMOTION.read_text(encoding="utf-8")) or {}
    return bool(data.get("automatic", True))


def parse_images(raw: Any) -> dict[str, str]:
    if raw is None:
        return {}
    if not isinstance(raw, dict):
        raise SystemExit("images must be a mapping of name -> {digest}")
    images: dict[str, str] = {}
    for name, entry in raw.items():
        key = str(name)
        if not isinstance(entry, dict):
            raise SystemExit(f"images.{key} must be a mapping with digest")
        digest = str(entry.get("digest") or "")
        if not DIGEST_RE.fullmatch(digest):
            raise SystemExit(f"Invalid images.{key}.digest")
        images[key] = digest
    return images


def parse_payload(raw: str) -> ArtifactPublished:
    payload = json.loads(raw)
    if payload.get("schema_version", 1) != 1:
        raise SystemExit(f"Unsupported schema_version: {payload.get('schema_version')}")
    digest = str(payload["digest"])
    commit = str(payload["source_commit"])
    if not DIGEST_RE.fullmatch(digest):
        raise SystemExit("Invalid digest")
    if not COMMIT_RE.fullmatch(commit):
        raise SystemExit("Invalid source_commit")
    return ArtifactPublished(
        service=str(payload["service"]),
        repository=str(payload["repository"]),
        digest=digest,
        source_commit=commit,
        ci_run_id=int(payload["ci_run_id"]),
        ci_run_attempt=int(payload["ci_run_attempt"]),
        version=str(payload.get("version") or ""),
        images=parse_images(payload.get("images")),
    )


def wait_for_workflow_success(artifact: ArtifactPublished) -> None:
    path = f"/repos/{artifact.repository}/actions/runs/{artifact.ci_run_id}"
    run = github_api(path)
    if run.get("head_sha") != artifact.source_commit:
        raise SystemExit("CI run head_sha does not match source_commit")
    if run.get("status") != "completed" or run.get("conclusion") != "success":
        status = run.get("status")
        conclusion = run.get("conclusion")
        raise SystemExit(f"CI run not successful yet: status={status} conclusion={conclusion}")


def verify_digest(artifact: ArtifactPublished, image_repository: str) -> None:
    if not image_repository.startswith("ghcr.io/"):
        raise SystemExit(f"Unsupported registry for {image_repository}")
    package = image_repository.removeprefix("ghcr.io/")
    scope = urllib.parse.urlencode({"service": "ghcr.io", "scope": f"repository:{package}:pull"})
    token = json.loads(request(f"https://ghcr.io/token?{scope}", {}))["token"]
    headers = {"Authorization": f"Bearer {token}", "Accept": MANIFEST_ACCEPT}
    try:
        manifest = request(f"https://ghcr.io/v2/{package}/manifests/{artifact.digest}", headers)
    except urllib.error.HTTPError as exc:
        raise SystemExit(f"Digest not found in GHCR: {exc}") from exc

    body = json.loads(manifest)
    if body.get("mediaType", "").endswith("index.v1+json") or "manifests" in body:
        return

    config_digest = body.get("config", {}).get("digest")
    if not config_digest:
        return
    auth = {"Authorization": f"Bearer {token}"}
    blob = request(f"https://ghcr.io/v2/{package}/blobs/{config_digest}", auth)
    image = json.loads(blob)
    labels = (image.get("config") or {}).get("Labels") or {}
    revision = labels.get("org.opencontainers.image.revision")
    source = (labels.get("org.opencontainers.image.source") or "").lower()
    expected_source = f"https://github.com/{artifact.repository}".lower()
    if revision and revision != artifact.source_commit:
        raise SystemExit("Image revision label does not match source_commit")
    if source and source != expected_source:
        raise SystemExit("Image source label does not match repository")
    if image.get("architecture") not in {None, "amd64"}:
        raise SystemExit("Image architecture must be amd64")


def read_release(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    if not isinstance(data, dict):
        raise SystemExit(f"Invalid release file: {path}")
    return data


def write_release(path: Path, artifact: ArtifactPublished, *, current: dict[str, Any]) -> None:
    images = dict(artifact.images or {})
    if not images:
        existing = current.get("images") or {}
        if isinstance(existing, dict):
            for name, entry in existing.items():
                if isinstance(entry, dict) and entry.get("digest"):
                    images[str(name)] = str(entry["digest"])

    payload: dict[str, Any] = {
        "image": {"digest": artifact.digest},
        "release": {
            "version": artifact.version or "",
            "commit": artifact.source_commit,
            "ciRunId": str(artifact.ci_run_id),
            "ciRunAttempt": str(artifact.ci_run_attempt),
        },
    }
    if images:
        payload["images"] = {name: {"digest": digest} for name, digest in sorted(images.items())}

    tmp = path.with_suffix(".yaml.tmp")
    tmp.write_text(yaml.safe_dump(payload, sort_keys=False), encoding="utf-8")
    tmp.replace(path)


def promote(artifact: ArtifactPublished) -> str:
    if not promotion_enabled():
        return "Stage promotion paused"

    registry = load_registry()
    if artifact.service not in registry:
        raise SystemExit(f"Unknown service: {artifact.service}")

    service = registry[artifact.service]
    if "stage" not in service.get("environments", []):
        raise SystemExit(f"Service {artifact.service} is not registered for stage")
    if artifact.repository.lower() != str(service["sourceRepository"]).lower():
        raise SystemExit("source repository does not match service registry")

    release_path = ROOT / "environments" / "stage" / artifact.service / "release.yaml"
    if not release_path.exists():
        raise SystemExit(f"Service is not onboarded: {release_path}")

    current = read_release(release_path)
    current_digest = (current.get("image") or {}).get("digest") or ""
    images_value = current.get("images")
    raw_images: dict[str, Any] = images_value if isinstance(images_value, dict) else {}
    current_images = {
        str(name): str((entry or {}).get("digest") or "")
        for name, entry in raw_images.items()
        if isinstance(entry, dict)
    }
    desired_images = dict(artifact.images or {})

    def as_int(value: Any, default: int = 0) -> int:
        try:
            return int(value)
        except TypeError, ValueError:
            return default

    current_run = as_int((current.get("release") or {}).get("ciRunId"))
    current_attempt = as_int((current.get("release") or {}).get("ciRunAttempt"))

    images_unchanged = (not desired_images) or all(
        current_images.get(name) == digest for name, digest in desired_images.items()
    )
    if current_digest == artifact.digest and images_unchanged:
        return "No-op: digest already desired"

    if (artifact.ci_run_id, artifact.ci_run_attempt) < (current_run, current_attempt):
        raise SystemExit("Refusing stale candidate")

    wait_for_workflow_success(artifact)
    image_repository = str(service["imageRepository"])
    verify_digest(artifact, image_repository)
    for digest in desired_images.values():
        verify_digest(
            ArtifactPublished(
                service=artifact.service,
                repository=artifact.repository,
                digest=digest,
                source_commit=artifact.source_commit,
                ci_run_id=artifact.ci_run_id,
                ci_run_attempt=artifact.ci_run_attempt,
            ),
            image_repository,
        )
    write_release(release_path, artifact, current=current)
    extra = f" +{','.join(sorted(desired_images))}" if desired_images else ""
    return f"Promoted {artifact.service} -> {artifact.digest}{extra}"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--payload-file",
        type=Path,
        help="JSON file with artifact-published client_payload",
    )
    parser.add_argument("--payload", help="Inline JSON client_payload")
    args = parser.parse_args(argv)

    if args.payload_file:
        raw = args.payload_file.read_text(encoding="utf-8")
    elif args.payload:
        raw = args.payload
    elif os.environ.get("CLIENT_PAYLOAD"):
        raw = os.environ["CLIENT_PAYLOAD"]
    else:
        raise SystemExit("Provide --payload, --payload-file, or CLIENT_PAYLOAD")

    artifact = parse_payload(raw)
    print(promote(artifact))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
