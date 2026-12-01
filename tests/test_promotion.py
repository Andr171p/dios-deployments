import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import promote


class PromotionTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        stage = Path(tmp.name)
        replacement = patch.object(promote, "STAGE", stage)
        replacement.start()
        self.addCleanup(replacement.stop)
        self.release = stage / "release.json"
        self.old = {"digest": "sha256:" + "a" * 64, "commit": "a" * 40, "run": 2, "attempt": 1}
        self.release.write_text(json.dumps({"release": self.old}))
        self.policy = stage / "promotion.json"
        self.policy.write_text('{"automatic": true}')

    @patch.object(promote, "candidate")
    def test_freeze_is_respected(self, candidate):
        self.policy.write_text('{"automatic": false}')
        promote.main()
        candidate.assert_not_called()

    @patch.object(promote, "candidate")
    def test_retagged_or_stale_run_cannot_replace_stage(self, candidate):
        for run in (1, 2):
            candidate.return_value = {**self.old, "digest": "sha256:" + "c" * 64, "run": run}
            with self.assertRaises(SystemExit):
                promote.main()
        self.assertEqual(json.loads(self.release.read_text())["release"], self.old)

    @patch.object(promote, "github")
    @patch.object(promote, "candidate")
    def test_only_current_verified_candidate_is_written(self, candidate, github):
        new = {**self.old, "commit": "b" * 40, "run": 3}
        candidate.return_value = new
        github.return_value = {"object": {"sha": "c" * 40}}
        promote.main()
        self.assertEqual(json.loads(self.release.read_text())["release"], self.old)
        github.return_value = {"object": {"sha": new["commit"]}}
        promote.main()
        self.assertEqual(json.loads(self.release.read_text())["release"], new)

    @patch.object(promote, "registry_digest")
    @patch.object(promote, "github")
    def test_failed_ci_never_reads_registry(self, github, registry):
        sha = self.old["commit"]
        github.side_effect = [{"object": {"sha": sha}}, {"workflow_runs": [{
            "head_sha": sha, "head_branch": "main", "event": "push", "conclusion": "failure",
            "head_repository": {"full_name": promote.SOURCE}}]}]
        self.assertIsNone(promote.candidate())
        registry.assert_not_called()
