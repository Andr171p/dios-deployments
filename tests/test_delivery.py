import importlib.util
import json
import subprocess
import sys
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from temporary import application

spec = importlib.util.spec_from_file_location("demo", ROOT / "scripts/approve-demo.py")
demo = importlib.util.module_from_spec(spec)
spec.loader.exec_module(demo)


class DeliveryTests(unittest.TestCase):
    def test_persistent_rollouts(self):
        release = json.loads((ROOT / "environments/stage/release.json").read_text())["release"]
        for env in ("stage", "demo"):
            rendered = subprocess.check_output([
                "helm", "template", "media", "charts/dios-service", "-f", "environments/media.yml",
                "-f", f"environments/{env}/media.yml", "-f", "environments/stage/release.json",
            ], cwd=ROOT, text=True)
            resources = {(d["kind"], d["metadata"]["name"]): d for d in yaml.safe_load_all(rendered) if d}
            for role in ("api", "worker", "outbox"):
                deploy = resources["Deployment", f"media-{role}"]
                container = deploy["spec"]["template"]["spec"]["containers"][0]
                security = deploy["spec"]["template"]["spec"]["securityContext"]
                self.assertEqual((security["runAsUser"], security["runAsGroup"]), (10001, 10001))
                self.assertEqual(container["image"], f"ghcr.io/andr171p/dio.media.srv@{release['digest']}")
            self.assertEqual(resources["Ingress", "media"]["spec"]["rules"][0]["host"], f"media.{env}.dios.internal")
            for name, phase in [("migration", "Sync"), ("smoke", "PostSync")]:
                self.assertEqual(resources["Job", f"media-{name}"]["metadata"]["annotations"]["argocd.argoproj.io/hook"], phase)

    def test_demo_requires_successful_smoke(self):
        status = {"health": {"status": "Healthy"}, "sync": {"status": "Synced", "revisions": ["a", "a", "b"]},
                  "operationState": {"phase": "Failed"}}
        with self.assertRaises(SystemExit):
            demo.require_stage({"status": status}, {"digest": "sha256:unused"}, [])

    def test_demo_accepts_live_verified_image_after_unrelated_git_change(self):
        release = {"digest": "sha256:" + "f" * 64, "commit": "a" * 40}
        result = {"sources": [{"helm": {"parameters": [{"name": "release.digest", "value": release["digest"]}]}}],
                  "resources": [{"kind": "Job", "name": "media-smoke", "hookType": "PostSync", "hookPhase": "Succeeded"}]}
        app = {"metadata": {"annotations": {"dios.internal/source-commit": release["commit"]}},
               "status": {"health": {"status": "Healthy"}, "sync": {"status": "Synced"},
                          "operationState": {"phase": "Succeeded", "syncResult": result}}}
        container = {"image": "ghcr.io/andr171p/dio.media.srv@" + release["digest"]}
        deploy = {"metadata": {"name": "media-api", "generation": 2},
                  "spec": {"template": {"spec": {"containers": [container]}}, "replicas": 1},
                  "status": {"observedGeneration": 2, "updatedReplicas": 1, "availableReplicas": 1}}
        demo.require_stage(app, release, [deploy])
        container["image"] = "unexpected"
        with self.assertRaises(SystemExit):
            demo.require_stage(app, release, [deploy])

    def test_temporary_cannot_target_demo(self):
        with self.assertRaises(SystemExit):
            application("dios-demo", "a" * 40, "sha256:" + "b" * 64)
        spec = application("dios-test-123", "a" * 40, "sha256:" + "b" * 64)["spec"]
        self.assertEqual(spec["project"], "dios-quality")
        self.assertTrue(all(source["targetRevision"] == "a" * 40 for source in spec["sources"]))
