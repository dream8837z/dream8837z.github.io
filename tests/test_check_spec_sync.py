"""H-09 / 7.5: scripts/check_spec_sync.py extracts 6 and 8 test names and reports missing ones per repo."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import check_spec_sync  # noqa: E402

PLAN = """# plan
## 0. rules
3a. owner order. H-04a·H-04b 및 이 경로를 건드리는 모든 작업은 취소된 항목이다.
## 6. R
| ID | 최종값 | 테스트(저장소 tests/) | 소유 |
|---|---|---|---|
| R-01 | x \\| y | `test_index_rules.py` | WS-2·3 |
| R-10 | ads | `test_no_ads_hub.py` | WS-1 |
## 8. WS
### WS-1 hub
| ID | P | 파일 | 변경 | 검증 |
|---|---|---|---|---|
| H-27 | P0 | a | b | `bash tests/test_safe_push.sh`, `test_alpha.py` |
| H-04a | P0 | v | v | `tests/test_risk_guard.py` |
| H-04·04b | P0 | v | v | `test_state_gone.py` |
### WS-2 pseo
| ID | P | 파일 | 변경 | 검증 |
|---|---|---|---|---|
| P-01 | P0 | a | b | `test_pseo_only.py` |
## 9. next
| x | `test_not_counted.py` |
"""


class TestCheckSpecSync(unittest.TestCase):
    def test_extract(self):
        owned = check_spec_sync.extract(PLAN)
        self.assertEqual(owned[1], {"test_no_ads_hub.py", "test_safe_push.sh", "test_alpha.py"})
        self.assertEqual(owned[2], {"test_index_rules.py", "test_pseo_only.py"})
        self.assertEqual(owned[3], {"test_index_rules.py"})
        self.assertEqual(owned[5], set())

    def test_row_ids(self):
        self.assertEqual(check_spec_sync.row_ids("H-04·04b"), {"H-04", "H-04b"})
        self.assertEqual(check_spec_sync.row_ids("H-10·17·19"), {"H-10", "H-17", "H-19"})

    def test_cli_reports_missing_and_passes_when_complete(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / "plan.md").write_text(PLAN, encoding="utf-8")
            repo = d / "dream8837z.github.io"
            (repo / "tests").mkdir(parents=True)
            (repo / "tests/test_safe_push.sh").write_text("")
            (repo / "tests/test_no_ads_hub.py").write_text("")
            cmd = [sys.executable, str(ROOT / "scripts/check_spec_sync.py"), str(d / "plan.md"), str(repo)]
            r = subprocess.run(cmd, capture_output=True, text=True)
            self.assertEqual(r.returncode, 1)
            self.assertIn("1 missing: test_alpha.py", r.stdout)
            (repo / "tests/test_alpha.py").write_text("")
            r = subprocess.run(cmd, capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout)
            r = subprocess.run(cmd[:3] + [str(d)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 2)

    def test_real_plan_hub_has_no_missing(self):
        plan = Path("/home/user/YGGDRASIL_PLAN.md")
        if not plan.exists():
            self.skipTest("plan not present")
        owned = check_spec_sync.extract(plan.read_text(encoding="utf-8"))
        self.assertEqual(sorted(owned[1] - check_spec_sync.present(ROOT)), [])


if __name__ == "__main__":
    unittest.main()
