from __future__ import annotations

import json
from pathlib import Path

import promote
import validate

ROOT = Path(__file__).resolve().parents[1]


def test_registry_contains_media() -> None:
    registry = validate.load_registry()
    assert "media" in registry
    assert registry["media"]["sourceRepository"] == "Andr171p/dio.media.srv"


def test_stage_media_files_exist() -> None:
    service_dir = ROOT / "environments" / "stage" / "media"
    validate.require_files(service_dir)
    values = validate.merged_values(service_dir)
    assert values["image"]["repository"] == "ghcr.io/andr171p/dio.media.srv"
    assert values["workloads"]["api"]["port"] == 8000
    assert "media-runtime-secrets" in values["sealedSecrets"]


def test_validate_app_stage_media() -> None:
    registry = validate.load_registry()
    warnings = validate.validate_app(
        "stage",
        "media",
        ROOT / "environments" / "stage" / "media",
        registry,
    )
    assert warnings == []
    values = validate.merged_values(ROOT / "environments" / "stage" / "media")
    assert "worker-core" in values["workloads"]
    assert "worker-transcription" in values["workloads"]
    assert values["workloads"]["worker-transcription"]["imageKey"] == "transcription"
    assert "media-inference-secrets" in values["sealedSecrets"]


def test_artifact_payload_roundtrip() -> None:
    payload = {
        "schema_version": 1,
        "service": "media",
        "repository": "Andr171p/dio.media.srv",
        "digest": "sha256:" + ("a" * 64),
        "source_commit": "b" * 40,
        "ci_run_id": 12,
        "ci_run_attempt": 1,
        "images": {"transcription": {"digest": "sha256:" + ("c" * 64)}},
    }
    artifact = promote.parse_payload(json.dumps(payload))
    assert artifact.service == "media"
    assert artifact.ci_run_id == 12
    assert artifact.images == {"transcription": "sha256:" + ("c" * 64)}
