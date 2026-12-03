"""H-04a: vembit workflow safety order and kill switches (stdlib only, no PyYAML needed)."""

from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WF = ROOT / ".github" / "workflows" / "vembit_btc_autopilot.yml"


def _steps(text: str):
    """Return (index, name, body) for each '- name:'/'- uses:' step under steps:."""
    out = []
    chunks = re.split(r"\n      - ", text.split("    steps:", 1)[1])
    for i, chunk in enumerate(chunks[1:]):
        out.append((i, chunk))
    return out


class TestVembitWorkflowOrder(unittest.TestCase):
    def setUp(self) -> None:
        self.text = WF.read_text(encoding="utf-8")
        self.steps = _steps(self.text)

    def _index(self, needle: str) -> int:
        for i, body in self.steps:
            if needle in body:
                return i
        self.fail(f"step containing {needle!r} not found")

    def test_unittest_before_run(self) -> None:
        self.assertLess(self._index("python -m unittest"), self._index("python -m vembit_engine run"))

    def test_no_continue_on_error(self) -> None:
        self.assertNotIn("continue-on-error", self.text)

    def test_job_if_has_kill_and_paused(self) -> None:
        m = re.search(r"^    if: (.+)$", self.text, re.M)
        self.assertIsNotNone(m)
        self.assertIn("vars.AUTOPILOT_KILL != 'true'", m.group(1))
        self.assertIn("vars.AUTOPILOT_PAUSED != 'true'", m.group(1))

    def test_live_default_false_and_var_gate(self) -> None:
        self.assertRegex(self.text, r'default: "false"')
        self.assertNotRegex(self.text, r"live_enabled \|\| 'true'")
        live_line = [l for l in self.text.splitlines() if "VEMBIT_LIVE_ENABLED:" in l][0]
        self.assertIn("vars.VEMBIT_LIVE_ENABLED == 'true'", live_line)
        self.assertTrue(live_line.rstrip().endswith("|| 'false' }}"))

    def test_timeout_and_no_commit(self) -> None:
        self.assertIn("timeout-minutes: 15", self.text)
        for bad in ("git push", "git commit", "upload-artifact", "|| true", "contents: write"):
            self.assertNotIn(bad, self.text)

    def test_state_via_cache(self) -> None:
        self.assertIn("actions/cache/restore", self.text)
        self.assertIn("actions/cache/save", self.text)
        self.assertIn("vembit-state-${{ github.run_id }}", self.text)


if __name__ == "__main__":
    unittest.main()
