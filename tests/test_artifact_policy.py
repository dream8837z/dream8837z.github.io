"""Plan 7.3 artifact allow list (hub copy). Names subset of the list, glob paths only, retention <= 14."""
import re
import unittest

from tests._wf import all_workflows, load

ALLOWED = {"token_health", "ai-company-daily-output", "shortform-agency-daily-deliverables", "expert-evolution-report",
           "daily-shorts-*", "review-packages"}
CONTENT = {"ai-company-daily-output", "shortform-agency-daily-deliverables", "expert-evolution-report", "daily-shorts-*", "review-packages"}
GLOB = re.compile(r".*\*\.(mp4|png|jpg|webp|html|md|json)$")
SECRETISH = re.compile(r"secrets\.|token|apiKey|refresh|Authorization", re.I)


def _name_ok(name):
    return any(name == a or (a.endswith("*") and name.startswith(a[:-1])) or name.startswith("last_good_") for a in ALLOWED)


class TestArtifactPolicy(unittest.TestCase):
    def _uploads(self):
        for wf in all_workflows():
            for job in load(wf)["jobs"].values():
                for step in job["steps"]:
                    if "upload-artifact" in str(step.get("uses", "")):
                        yield wf, step

    def test_names_and_paths(self):
        for wf, step in self._uploads():
            w = step["with"]
            self.assertTrue(_name_ok(w["name"]), f"{wf}: {w['name']}")
            self.assertLessEqual(int(w.get("retention-days", 90)), 14, f"{wf}: {w['name']}")
            paths = [p.strip() for p in str(w["path"]).splitlines() if p.strip()]
            if w["name"] in CONTENT:
                for p in paths:
                    self.assertRegex(p, GLOB, f"{wf}: {p}")
                    self.assertNotRegex(p, r"(^|/)data/|\.log$|state|ledger", f"{wf}: {p}")
            if w["name"] == "token_health":
                self.assertEqual(paths, ["${{ runner.temp }}/token_health.json"])
            self.assertIsNone(SECRETISH.search(str(w["path"]).replace("token_health", "")), f"{wf}: {w['path']}")

    def test_token_health_keys_fixed(self):
        import sys
        from pathlib import Path
        root = Path(__file__).resolve().parent.parent
        sys.path.insert(0, str(root / "autopilot/shortform-agency-autopilot"))
        import os
        import tempfile
        from agency_engine import youtube_publisher as yp
        with tempfile.TemporaryDirectory() as d:
            os.environ["RUNNER_TEMP"] = d
            try:
                h = yp.write_token_health("ok")
            finally:
                os.environ.pop("RUNNER_TEMP", None)
            import json
            self.assertEqual(set(json.loads((Path(d) / "token_health.json").read_text())), {"status", "reason", "ts"})
        self.assertEqual(set(h), {"status", "reason", "ts"})

    def test_vembit_has_no_artifact(self):
        for wf, step in self._uploads():
            self.assertNotEqual(wf, "vembit_btc_autopilot.yml")


if __name__ == "__main__":
    unittest.main()
