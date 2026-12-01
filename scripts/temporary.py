"""Render an on-demand Argo Application pinned to a GitOps revision and Stage image."""
import argparse
import json
import re
import sys


def application(namespace, revision, digest):
    if not re.fullmatch(r"dios-(?:test|recovery|sandbox)-[a-z0-9](?:[-a-z0-9]{0,30}[a-z0-9])?|dios-perf", namespace):
        sys.exit("Expected dios-test-ID, dios-sandbox-ID, dios-recovery-ID or dios-perf")
    if not re.fullmatch("[a-f0-9]{40}", revision) or not re.fullmatch("sha256:[a-f0-9]{64}", digest):
        sys.exit("Expected immutable Git revision and image digest")
    source = {"repoURL": "https://github.com/Andr171p/dios-deployments.git", "targetRevision": revision}
    return {"apiVersion": "argoproj.io/v1alpha1", "kind": "Application",
            "metadata": {"name": f"media-{namespace}", "namespace": "argocd",
                         "finalizers": ["resources-finalizer.argocd.argoproj.io"]},
            "spec": {"project": "dios-quality",
                     "destination": {"server": "https://kubernetes.default.svc", "namespace": namespace},
                     "sources": [{**source, "path": "charts/dios-service", "helm": {
                         "releaseName": "media", "valueFiles": ["$values/environments/media.yml"],
                         "parameters": [{"name": "release.digest", "value": digest, "forceString": True}]}},
                                 {**source, "ref": "values"}],
                     "syncPolicy": {"automated": {"prune": True, "selfHeal": True}}}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("namespace", "revision", "digest"):
        parser.add_argument(key)
    print(json.dumps(application(**vars(parser.parse_args()))))
