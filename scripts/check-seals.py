"""Only strictly scoped SealedSecrets may enter environment secret directories."""
import sys

import yaml


def check(obj, namespace):
    if obj["kind"] != "SealedSecret" or obj["apiVersion"] != "bitnami.com/v1alpha1":
        raise ValueError("Only SealedSecret resources are accepted here")
    meta = obj["metadata"]
    annotations = meta.get("annotations", {})
    if meta.get("namespace") != namespace or meta["name"] not in {"media-runtime", "ghcr-readonly"}:
        raise ValueError("Unexpected secret identity")
    if annotations.get("argocd.argoproj.io/sync-wave") != "-3" or any(
        annotations.get(f"sealedsecrets.bitnami.com/{scope}") == "true"
        for scope in ("cluster-wide", "namespace-wide")
    ):
        raise ValueError("Expected strict sealing and sync wave -3")
    if not obj["spec"].get("encryptedData") or any(
        key in obj["spec"].get("template", {}) for key in ("data", "stringData")
    ):
        raise ValueError("Store all sensitive values in encryptedData")


if __name__ == "__main__":
    for obj in yaml.safe_load_all(sys.stdin):
        if obj:
            check(obj, sys.argv[1])
