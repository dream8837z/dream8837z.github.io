"""H-03 / L-19: timeouts, own concurrency group, safe_push for committing workflows, kill switch, no Kakao."""
import re
import unittest

from tests._wf import WF_DIR, all_workflows, load


class TestWorkflowTimeouts(unittest.TestCase):
    def test_timeouts(self):
        for name in all_workflows():
            for job_id, job in load(name)["jobs"].items():
                t = job.get("timeout-minutes")
                self.assertIsNotNone(t, f"{name}:{job_id}")
                self.assertLessEqual(int(t), 90, f"{name}:{job_id}")

    def test_own_concurrency_group(self):
        pages = {"pages_artifact_deploy.yml", "rollback_deploy.yml"}  # H-20: shared `pages` group
        for name in all_workflows():
            c = load(name)["concurrency"]
            self.assertEqual(c["group"], "pages" if name in pages else "${{ github.workflow }}", name)
            self.assertFalse(c["cancel-in-progress"], name)

    def test_paused_switch(self):
        for name in all_workflows():
            for job_id, job in load(name)["jobs"].items():
                self.assertIn("vars.AUTOPILOT_PAUSED != 'true'", str(job.get("if")), f"{name}:{job_id}")

    def test_committing_workflows_use_safe_push(self):
        for name in all_workflows():
            text = (WF_DIR / name).read_text(encoding="utf-8")
            if "git commit" not in text:
                continue
            self.assertIn("scripts/safe_push.sh", text, name)
            self.assertNotRegex(text, r"git push|git pull", name)
            self.assertIn("fetch-depth: 0", text, name)
            self.assertIn("ygg-drops-", text, name)

    def test_failure_policy_grep(self):
        rx = re.compile(r"(push|pull|commit|git add|cp|mv|rsync).*\|\| true")
        for name in all_workflows():
            for i, line in enumerate((WF_DIR / name).read_text(encoding="utf-8").splitlines(), 1):
                self.assertIsNone(rx.search(line), f"{name}:{i}")

    def test_no_kakao_and_no_direct_interpolation(self):
        rx = re.compile(r"run:.*\$\{\{ *(github\.event|inputs)")
        for name in all_workflows():
            text = (WF_DIR / name).read_text(encoding="utf-8")
            self.assertEqual(text.count("KAKAO_"), 0, name)
            self.assertIsNone(rx.search(text), name)
            for job in load(name)["jobs"].values():
                for step in job["steps"]:
                    self.assertNotRegex(str(step.get("run", "")), r"\$\{\{ *(github\.event|inputs)", name)


if __name__ == "__main__":
    unittest.main()
