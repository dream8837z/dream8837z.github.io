"""Plan 7.6: docs/ROLLBACK.md holds the 6-repo pause loop, run cancel, revert and redeploy steps, and checks."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOC = ROOT / "docs/ROLLBACK.md"
REPOS = ["dream8837z.github.io", "pseo-revenue-autopilot", "devtool-ai-utility-autopilot",
         "passive-income-microsaas-autopilot", "youtube-shorts-autopilot", "shopping_shorts_automation"]


class TestRollbackDoc(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = DOC.read_text(encoding="utf-8")

    def test_six_repo_pause_loop(self):
        m = re.search(r'^REPOS="([^"]+)"', self.text, re.M)
        self.assertIsNotNone(m)
        self.assertEqual(m.group(1).split(), REPOS)
        self.assertIn('for r in $REPOS; do', self.text)
        self.assertIn('gh variable set AUTOPILOT_PAUSED -b true -R "dream8837z/$r"', self.text)
        self.assertIn('gh variable set AUTOPILOT_PAUSED -b false -R "dream8837z/$r"', self.text)

    def test_cancels_in_progress_and_queued_runs(self):
        self.assertIn("for s in in_progress queued; do", self.text)
        self.assertIn("--json databaseId,status,workflowDatabaseId", self.text)
        self.assertIn('xargs -r -n1 gh run cancel -R "dream8837z/$r"', self.text)

    def test_frozen_workflows_untouched(self):
        frozen = re.search(r"^FROZEN_RE='([^']+)'", self.text, re.M).group(1)
        for wf in ("vembit_btc_autopilot.yml", "mlops_fleet_evolution.yml"):
            self.assertRegex(f".github/workflows/{wf}", frozen)  # the cancel loop skips these workflow ids
            self.assertIn(wf, self.text)
        for wf in ("keepalive.yml", "daily_autopilot_cloud.yml", "rollback_deploy.yml"):
            self.assertNotRegex(f".github/workflows/{wf}", frozen)
        self.assertIn('--argjson skip "$(frozen_ids "$r")"', self.text)
        self.assertIn("index($w) | not)", self.text)
        self.assertIn("소유자 동결", self.text)

    def test_revert_and_redeploy(self):
        self.assertIn("git -C \"$r\" revert -m 1 <merge-sha>", self.text)
        self.assertIn("revert <sha>", self.text)
        self.assertIn("gh workflow run rollback_deploy.yml -R dream8837z/dream8837z.github.io -f sha=", self.text)
        self.assertTrue((ROOT / ".github/workflows/rollback_deploy.yml").is_file())
        self.assertNotRegex(self.text, r"push\s+(-f|--force)")
        self.assertNotIn("push origin main", self.text)

    def test_verify_section(self):
        verify = self.text.split("## ③ 확인", 1)[1]
        self.assertIn("gh variable get AUTOPILOT_PAUSED", verify)
        self.assertIn("active_runs", verify)
        self.assertIn("gh run list", verify)


if __name__ == "__main__":
    unittest.main()
