"""Reconcile Stage to the successful Media main build using public, read-only APIs."""
import hashlib
import json
import os
import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STAGE = ROOT / "environments/stage"
SOURCE = "Andr171p/dio.media.srv"
PACKAGE = SOURCE.lower()
API = f"https://api.github.com/repos/{SOURCE}"
REGISTRY = f"https://ghcr.io/v2/{PACKAGE}"
MANIFEST = "application/vnd.docker.distribution.manifest.v2+json, application/vnd.oci.image.manifest.v1+json"


class RegistryRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        redirected = super().redirect_request(req, fp, code, msg, headers, newurl)
        if redirected and urllib.parse.urlsplit(req.full_url).netloc != urllib.parse.urlsplit(newurl).netloc:
            redirected.remove_header("Authorization")
        return redirected


def request(url, headers):
    req = urllib.request.Request(url, headers={"User-Agent": "DIOS-promotion", **headers})
    with urllib.request.build_opener(RegistryRedirect()).open(req, timeout=30) as response:
        return response.read()


def github(path):
    token = os.environ.get("GH_TOKEN")
    return json.loads(request(API + path, {"Authorization": f"Bearer {token}"} if token else {}))


def registry_digest(commit, run_id, attempt):
    scope = urllib.parse.urlencode({"service": "ghcr.io", "scope": f"repository:{PACKAGE}:pull"})
    token = json.loads(request(f"https://ghcr.io/token?{scope}", {}))["token"]
    headers = {"Authorization": f"Bearer {token}"}
    tag = f"candidate-{commit}-{run_id}-{attempt}"
    manifest = request(f"{REGISTRY}/manifests/{tag}", {**headers, "Accept": MANIFEST})
    config = json.loads(manifest)["config"]["digest"]
    if not re.fullmatch(r"sha256:[0-9a-f]{64}", config):
        raise ValueError("Invalid image config descriptor")
    blob = request(f"{REGISTRY}/blobs/{config}", headers)
    if "sha256:" + hashlib.sha256(blob).hexdigest() != config:
        raise ValueError("Image config checksum mismatch")
    image = json.loads(blob)
    labels = image["config"]["Labels"]
    if (image["os"], image["architecture"], labels["org.opencontainers.image.revision"],
        labels["org.opencontainers.image.source"].lower()) != (
        "linux", "amd64", commit, f"https://github.com/{PACKAGE}"
    ):
        raise ValueError("Image labels or platform do not match the successful CI run")
    return "sha256:" + hashlib.sha256(manifest).hexdigest()


def candidate():
    commit = github("/git/ref/heads/main")["object"]["sha"]
    if not re.fullmatch("[a-f0-9]{40}", commit):
        raise ValueError("Invalid source revision")
    runs = github(f"/actions/workflows/ci.yml/runs?branch=main&event=push&head_sha={commit}&per_page=1")
    if not runs["workflow_runs"]:
        return None
    run = runs["workflow_runs"][0]
    if (run["head_sha"], run["head_branch"], run["event"], run["conclusion"],
        run["head_repository"]["full_name"].lower()) != (commit, "main", "push", "success", PACKAGE):
        return None
    return {"digest": registry_digest(commit, run["id"], run["run_attempt"]),
            "commit": commit, "run": run["id"], "attempt": run["run_attempt"]}


def main():
    if json.loads((STAGE / "promotion.json").read_text())["automatic"] is not True:
        print("Stage promotion paused")
        return
    path = STAGE / "release.json"
    old = json.loads(path.read_text())["release"]
    new = candidate()
    if not new or new == old:
        print("No new successful candidate")
        return
    if (new["run"], new["attempt"]) <= (old.get("run", 0), old.get("attempt", 0)):
        sys.exit("Refusing to overwrite Stage with a stale or retagged candidate")
    if github("/git/ref/heads/main")["object"]["sha"] != new["commit"]:
        print("Source advanced during verification, retry on next run")
        return
    path.write_text(json.dumps({"release": new}, indent=2) + "\n", encoding="utf-8")
    print(f"Media {new['commit']} -> {new['digest']}")


if __name__ == "__main__":
    main()
