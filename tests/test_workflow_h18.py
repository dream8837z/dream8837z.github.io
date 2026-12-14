"""H-18 / H-24: cron minutes off :00/:30, Node24 action majors, keepalive.yml (no commits, actions: write)."""
import re
import unittest

from tests._wf import WF_DIR, all_workflows, load

# Node24 majors (checked against each action's action.yml `runs.using`, 2026-12-03;
# checkout/setup-python/upload-artifact/cache raised by Dependabot merges on main, 2026-12-14).
NODE24 = {
    "actions/checkout": 7,
    "actions/setup-python": 7,
    "actions/upload-artifact": 7,
    "actions/download-artifact": 7,
    "actions/cache": 6,
    "actions/cache/restore": 6,
    "actions/cache/save": 6,
    "actions/configure-pages": 6,
    "actions/upload-pages-artifact": 5,
    "actions/deploy-pages": 5,
}


def _uses(name):
    for job in load(name)["jobs"].values():
        for step in job.get("steps", []):
            if "uses" in step:
                yield step["uses"]


class TestWorkflowH18(unittest.TestCase):
    def test_cron_minute_not_00_or_30(self):
        for name in all_workflows():
            for item in (load(name)["on"] or {}).get("schedule", []) or []:
                minute = item["cron"].split()[0]
                for m in re.split(r"[,/-]", minute):
                    self.assertNotIn(m, {"0", "00", "30", "*"}, f"{name}: {item['cron']}")

    def test_node24_majors(self):
        for name in all_workflows():
            for uses in _uses(name):
                action, _, ref = uses.partition("@")
                if action.startswith("./"):
                    continue
                self.assertIn(action, NODE24, f"{name}: {uses} (add its Node24 major)")
                m = re.fullmatch(r"v(\d+)", ref)
                if m:
                    self.assertEqual(int(m.group(1)), NODE24[action], f"{name}: {uses}")
                else:
                    self.assertRegex(ref, r"^[0-9a-f]{40}$", f"{name}: {uses}")

    def test_keepalive(self):
        wf = load("keepalive.yml")
        text = (WF_DIR / "keepalive.yml").read_text(encoding="utf-8")
        self.assertEqual(wf["permissions"], {"actions": "write"})
        self.assertIn("schedule", wf["on"])
        self.assertIn("workflow_dispatch", wf["on"])
        self.assertNotRegex(text, r"git (commit|push|add)|actions/checkout")
        self.assertIn("/enable", text)
        # never re-enables a manually disabled workflow or the owner-frozen Vembit workflow
        self.assertIn("active|disabled_inactivity) ;;", text)
        self.assertIn(".github/workflows/vembit_btc_autopilot.yml) skipped", text)
        self.assertIn('DRY_RUN_INPUT: ${{ inputs.dry_run }}', text)


if __name__ == "__main__":
    unittest.main()
