"""H-04a hard daily caps: history failure, order count, daily loss, policy bypass."""

from __future__ import annotations

import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import MagicMock, patch

ENGINE_ROOT = Path(__file__).resolve().parent.parent
if str(ENGINE_ROOT) not in sys.path:
    sys.path.insert(0, str(ENGINE_ROOT))

from vembit_engine import evolver, risk_guard  # noqa: E402

NOW = datetime(2026, 12, 3, 12, 0, tzinfo=timezone.utc)
SIG = {
    "action": "long",
    "confidence": 0.8,
    "entry_price": 54000.0,
    "sl_price": 53000.0,
    "tp_price": 56000.0,
    "rr_ratio": 2.0,
}
ACCT = {"available": 200.0}


def _trade(hours_ago: float, pnl: float = 0.0):
    return {"time": (NOW - timedelta(hours=hours_ago)).isoformat(), "realizedPnl": pnl}


def _decide(history, policy=None):
    return risk_guard.validate_live_order(
        ACCT, [], SIG, policy or evolver.DEFAULT_POLICY, live_enabled=True, daily_history=history, now=NOW
    )


class TestRiskGuardDailyCaps(unittest.TestCase):
    def test_constants(self) -> None:
        self.assertEqual(risk_guard.HARD_MAX_DAILY_LOSS_USD, 10)
        self.assertEqual(risk_guard.HARD_MAX_ORDERS_PER_DAY, 4)

    def test_history_failure_rejected(self) -> None:
        for bad in (None, {"error": "x"}, [{"no_ts": 1}], [{"time": "not-a-date"}], ["str"]):
            d = _decide(bad)
            self.assertEqual(d["mode"], "REJECTED", bad)
            self.assertFalse(d["approved"])

    def test_empty_history_approved(self) -> None:
        self.assertEqual(_decide([])["mode"], "LIVE_APPROVED")

    def test_fifth_order_rejected(self) -> None:
        three = [_trade(1), _trade(2), _trade(3)]
        self.assertEqual(_decide(three)["mode"], "LIVE_APPROVED")
        four = three + [_trade(4)]
        d = _decide(four)
        self.assertEqual(d["mode"], "REJECTED")
        self.assertIn("order cap", d["reason"])

    def test_yesterday_orders_not_counted(self) -> None:
        old = [_trade(13 + i) for i in range(6)]  # 2026-12-02 UTC
        self.assertEqual(_decide(old)["mode"], "LIVE_APPROVED")

    def test_epoch_ms_timestamps(self) -> None:
        ms = int((NOW - timedelta(hours=1)).timestamp() * 1000)
        hist = [{"timestamp": ms, "pnl": -2.0}] * 4
        self.assertEqual(_decide(hist)["mode"], "REJECTED")

    def test_daily_loss_rejected(self) -> None:
        d = _decide([_trade(1, -6.0), _trade(2, -4.0)])
        self.assertEqual(d["mode"], "REJECTED")
        self.assertIn("loss cap", d["reason"])
        self.assertEqual(_decide([_trade(1, -9.99)])["mode"], "LIVE_APPROVED")

    def test_policy_cannot_bypass_caps(self) -> None:
        policy = dict(
            evolver.DEFAULT_POLICY,
            max_orders_per_day=100,
            HARD_MAX_ORDERS_PER_DAY=100,
            max_daily_loss_usd=1000,
            HARD_MAX_DAILY_LOSS_USD=1000,
        )
        four = [_trade(1), _trade(2), _trade(3), _trade(4)]
        self.assertEqual(_decide(four, policy)["mode"], "REJECTED")
        self.assertEqual(_decide([_trade(1, -10.0)], policy)["mode"], "REJECTED")
        self.assertNotIn("max_orders_per_day", evolver.POLICY_BOUNDS)
        self.assertNotIn("HARD_MAX_ORDERS_PER_DAY", evolver.DEFAULT_POLICY)

    def test_live_disabled_never_approves(self) -> None:
        d = risk_guard.validate_live_order(ACCT, [], SIG, evolver.DEFAULT_POLICY, live_enabled=False, daily_history=[])
        self.assertFalse(d["approved"])

    def test_cycle_history_exception_places_no_order(self) -> None:
        from vembit_engine import __main__ as vembit_main
        from tests.test_vembit_autopilot import _make_uptrend_candles

        candles = _make_uptrend_candles()
        client = MagicMock()
        client.api_key = "vbk_test"
        client.get_account.return_value = {"available": 200.0, "apiKey": {"name": "k", "scopes": ["trade"]}}
        client.get_positions.return_value = []
        client.get_ticker.return_value = {"price": candles[-1]["c"]}
        client.get_candles.return_value = candles
        client.get_history.side_effect = OSError("boom")
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            with patch.object(vembit_main, "VembitClient", return_value=client), patch.object(
                vembit_main, "DATA_DIR", tdir
            ), patch.object(evolver, "DATA_DIR", tdir):
                res = vembit_main.run_cycle(live_enabled=True, state_path=tdir / "state.json")
            saved = (tdir / "state.json").read_text(encoding="utf-8")
        client.place_order.assert_not_called()
        self.assertNotEqual(res["execution_mode"], "LIVE_APPROVED")
        for word in ("apiKeyName", "scopes", '"account"', '"equity"'):
            self.assertNotIn(word, saved)

    def test_default_live_flag_false(self) -> None:
        src = (ENGINE_ROOT / "vembit_engine" / "__main__.py").read_text(encoding="utf-8")
        self.assertIn('os.getenv("VEMBIT_LIVE_ENABLED", "false")', src)


if __name__ == "__main__":
    unittest.main()
