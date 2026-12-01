"""Prepare a reviewed Demo release from the live, successfully synced Stage."""
import json
import subprocess
import sys
from pathlib import Path


def read(*args):
    return subprocess.check_output(args, text=True).strip()


def require_stage(app, release, deployments):
    status = app["status"]
    sync = status["sync"]
    digest = release["digest"]
    result = status["operationState"].get("syncResult", {})
    sources = result.get("sources") or []
    parameters = sources[0].get("helm", {}).get("parameters", []) if sources else []
    smoke_passed = any(item.get("kind") == "Job" and item.get("name") == "media-smoke"
                      and item.get("hookType") == "PostSync" and item.get("hookPhase") == "Succeeded"
                      for item in result.get("resources", []))
    if (sync["status"] != "Synced" or status["health"]["status"] != "Healthy"
            or status["operationState"]["phase"] != "Succeeded"
            or app["metadata"]["annotations"]["dios.internal/source-commit"] != release["commit"]
            or not any(p["name"] == "release.digest" and p["value"] == digest for p in parameters)
            or not smoke_passed):
        sys.exit("Stage has not successfully synced and smoke-tested the selected revisions")
    expected = f"ghcr.io/andr171p/dio.media.srv@{digest}"
    for deploy in deployments:
        spec, state = deploy["spec"], deploy["status"]
        if (spec["template"]["spec"]["containers"][0]["image"] != expected
                or state["observedGeneration"] != deploy["metadata"]["generation"]
                or state.get("updatedReplicas", 0) != spec["replicas"]
                or state.get("availableReplicas", 0) != spec["replicas"]):
            sys.exit(f"Stage rollout incomplete: {deploy['metadata']['name']}")


def main():
    root = Path(read("git", "rev-parse", "--show-toplevel"))
    subprocess.run(["git", "fetch", "origin", "refs/heads/release/media-stage"], check=True)
    revision = read("git", "rev-parse", "FETCH_HEAD")
    record = read("git", "show", f"{revision}:environments/stage/release.json")
    digest = json.loads(record)["release"]["digest"]
    app = json.loads(read("kubectl", "-n", "argocd", "get", "application", "media-stage", "-o", "json"))
    deployments = json.loads(read("kubectl", "-n", "dios-stage", "get", "deploy",
                                  "media-api", "media-worker", "media-outbox", "-o", "json"))
    require_stage(app, json.loads(record)["release"], deployments["items"])
    (root / "environments/demo/release.json").write_text(record + "\n", encoding="utf-8")
    print(f"Demo candidate {digest}; review the change in a pull request")


if __name__ == "__main__":
    main()
