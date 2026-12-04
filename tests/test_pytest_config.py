"""Root `pytest -q` collects only the hub tests (no frozen autopilot/** or mlops-hq/** suites)."""
from __future__ import annotations

import configparser
import importlib.util
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FROZEN = ("autopilot", "mlops-hq")


class PytestConfig(unittest.TestCase):
    def test_testpaths_is_hub_tests(self):
        cp = configparser.ConfigParser()
        cp.read(ROOT / "pytest.ini", encoding="utf-8")
        self.assertEqual(cp["pytest"]["testpaths"].split(), ["tests"])
        nore = cp["pytest"]["norecursedirs"].split()
        for d in FROZEN:
            self.assertIn(d, nore)

    @unittest.skipUnless(importlib.util.find_spec("pytest"), "pytest not installed")
    def test_root_collection_is_clean(self):
        # --ignore keeps the frozen suites out even if the ini regresses; the nodeid check catches the regression.
        r = subprocess.run([sys.executable, "-m", "pytest", "--collect-only", "-q", "-p", "no:cacheprovider",
                            *[f"--ignore={d}" for d in FROZEN]],
                           cwd=ROOT, capture_output=True, text=True, timeout=300)
        self.assertEqual(r.returncode, 0, r.stdout[-2000:] + r.stderr[-2000:])
        ids = [l for l in r.stdout.splitlines() if "::" in l]
        self.assertGreater(len(ids), 50)
        self.assertEqual([i for i in ids if not i.startswith("tests/")], [])


if __name__ == "__main__":
    unittest.main()
