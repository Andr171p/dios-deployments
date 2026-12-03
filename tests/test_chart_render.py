from __future__ import annotations

import subprocess
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
CHART = ROOT / "charts" / "dios-service"
STAGE = ROOT / "environments" / "stage"
STAGE_MEDIA = STAGE / "media"


def helm_template() -> list[dict]:
    rendered = subprocess.check_output(
        [
            "helm",
            "template",
            "media",
            str(CHART),
            "--namespace",
            "dios-stage",
            "-f",
            str(STAGE / "defaults.yaml"),
            "-f",
            str(STAGE_MEDIA / "values.yaml"),
            "-f",
            str(STAGE_MEDIA / "release.yaml"),
            "-f",
            str(STAGE_MEDIA / "secrets.yaml"),
        ],
        cwd=ROOT,
        text=True,
    )
    return [doc for doc in yaml.safe_load_all(rendered) if doc]


def test_stage_media_renders_expected_workloads() -> None:
    resources = {(doc["kind"], doc["metadata"]["name"]): doc for doc in helm_template()}

    assert ("Deployment", "media-api") in resources
    assert ("Deployment", "media-worker") in resources
    assert ("Deployment", "media-outbox") in resources
    assert ("Service", "media-api") in resources
    assert ("Ingress", "media") in resources
    ingress = resources["Ingress", "media"]
    assert ingress["spec"]["rules"][0]["host"] == "media.stage.10.1.50.109.sslip.io"
    assert (
        ingress["metadata"]["annotations"][
            "traefik.ingress.kubernetes.io/router.entrypoints"
        ]
        == "web"
    )
    assert ("Job", "media-migrate") in resources
    assert ("Job", "media-smoke") in resources

    api = resources["Deployment", "media-api"]
    annotations = api["spec"]["template"]["metadata"]["annotations"]
    assert "checksum/config" in annotations
    assert "checksum/secrets" in annotations

    worker = resources["Deployment", "media-worker"]
    worker_labels = worker["spec"]["template"]["metadata"]["labels"]
    assert worker_labels["dios.internal/role"] == "media-ingestion-worker"

    migrate = resources["Job", "media-migrate"]
    assert migrate["metadata"]["annotations"]["argocd.argoproj.io/hook"] == "Sync"
    assert migrate["metadata"]["annotations"]["argocd.argoproj.io/sync-wave"] == "-1"

    # Empty sealedSecrets.encryptedData must not render SealedSecret objects yet.
    assert not any(kind == "SealedSecret" for kind, _ in resources)
