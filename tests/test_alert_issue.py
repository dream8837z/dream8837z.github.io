"""H-16a: ops report -> one autopilot-alert issue; unknown on missing/expired/cancelled data (GitHub API mocked)."""
import io
import json
import sys
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import ops_alert_report as oar  # noqa: E402


def _zip(payload: dict) -> bytes:
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("token_health.json", json.dumps(payload))
    return b.getvalue()


class FakeGH:
    def __init__(self, health=None, conclusion="success", artifact="ok", open_issue=False, fail_runs=False, current=999):
        self.health, self.conclusion, self.artifact = health or {"status": "ok", "reason": "", "ts": "t"}, conclusion, artifact
        self.open_issue, self.fail_runs, self.current = open_issue, fail_runs, current
        self.posts = []

    def get(self, path):
        if "/runs?status=completed" in path:
            if self.fail_runs:
                raise OSError("api down")
            return {"workflow_runs": [{"id": self.current, "conclusion": "success"},
                                      {"id": 1, "conclusion": self.conclusion, "updated_at": "2026-12-03T00:00:00Z", "html_url": "u"}]}
        if path.endswith("/jobs"):
            return {"jobs": [{"id": 7, "steps": [{"name": "Promo dispatch", "conclusion": "failure"}]}]}
        if "/annotations" in path:
            return [{"title": "safe_push_dropped"}]
        if path.endswith("/artifacts"):
            if self.artifact == "missing":
                return {"artifacts": []}
            return {"artifacts": [{"name": "token_health", "expired": self.artifact == "expired", "archive_download_url": "https://x/zip"}]}
        if path.startswith("/issues?"):
            return [{"number": 5, "title": oar.ISSUE_TITLE}] if self.open_issue else []
        raise AssertionError(path)

    def download(self, url):
        return _zip(self.health)

    def post(self, path, body):
        self.posts.append((path, body))


class TestAlertIssue(unittest.TestCase):
    def test_needs_reauth_creates_labelled_issue(self):
        gh = FakeGH(health={"status": "needs_reauth", "reason": "invalid_grant", "ts": "t"})
        rep = oar.run(gh, "999")
        self.assertEqual(rep["issue"], "created")
        path, body = gh.posts[0]
        self.assertEqual(path, "/issues")
        self.assertEqual(body["title"], oar.ISSUE_TITLE)
        self.assertEqual(body["labels"], ["autopilot-alert"])
        self.assertIn("invalid_grant", body["body"])

    def test_open_issue_gets_comment(self):
        gh = FakeGH(health={"status": "needs_reauth", "reason": "insufficient_scope", "ts": "t"}, open_issue=True)
        rep = oar.run(gh, "999")
        self.assertEqual(rep["issue"], "commented")
        self.assertEqual(gh.posts[0][0], "/issues/5/comments")
        self.assertEqual(len(gh.posts), 1)

    def test_current_run_excluded(self):
        rep = oar.collect(FakeGH(), "999")
        self.assertEqual(rep["workflows"]["daily_autopilot_cloud.yml"]["run_id"], 1)

    def test_missing_expired_cancelled_unknown(self):
        self.assertEqual(oar.collect(FakeGH(artifact="missing"), "999")["token_health"]["status"], "unknown")
        self.assertEqual(oar.collect(FakeGH(artifact="expired"), "999")["token_health"]["reason"], "artifact_expired")
        rep = oar.collect(FakeGH(conclusion="cancelled"), "999")
        self.assertEqual(rep["token_health"]["status"], "unknown")
        self.assertEqual(rep["workflows"]["mlops_fleet_evolution.yml"]["status"], "unknown")

    def test_api_failure_unknown_not_ok(self):
        rep = oar.run(FakeGH(fail_runs=True), "999", dry_run=True)
        self.assertEqual(rep["token_health"]["status"], "unknown")
        self.assertTrue(rep["problems"])

    def test_promo_and_drops_counted(self):
        rep = oar.collect(FakeGH(), "999")
        self.assertEqual(rep["promo"], "failure")
        self.assertEqual(rep["safe_push_dropped"], len(oar.WORKFLOWS))

    def test_all_ok_no_issue(self):
        gh = FakeGH()
        gh.get_orig = gh.get
        def get(path):
            if path.endswith("/jobs"):
                return {"jobs": [{"id": 7, "steps": [{"name": "Promo dispatch", "conclusion": "success"}]}]}
            if "/annotations" in path:
                return []
            return gh.get_orig(path)
        gh.get = get
        rep = oar.run(gh, "999")
        self.assertEqual(rep["problems"], [])
        self.assertEqual(gh.posts, [])


if __name__ == "__main__":
    unittest.main()
