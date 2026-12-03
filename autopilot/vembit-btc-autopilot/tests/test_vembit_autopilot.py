"""Unit tests for Vembit BTCUSD strategy, risk guardrails, and bounded evolution."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ENGINE_ROOT = Path(__file__).resolve().parent.parent
if str(ENGINE_ROOT) not in sys.path:
    sys.path.insert(0, str(ENGINE_ROOT))

from vembit_engine import evolver, risk_guard, strategy  # noqa: E402


def _make_uptrend_candles(n: int = 50, start: float = 50000.0, step: float = 120.0):
    candles = []
    price = start
    for i in range(n):
        o = price
        c = price + step
        h = c + 80.0
        l = o - 60.0
        candles.append({"t": 1700000000000 + i * 3600000, "o": o, "h": h, "l": l, "c": c, "v": 1000.0})
        price = c
    return candles


class TestVembitAutopilot(unittest.TestCase):
    def test_strategy_evaluates_uptrend_with_valid_rr(self) -> None:
        candles = _make_uptrend_candles()
        sig = strategy.evaluate_signal(candles, evolver.DEFAULT_POLICY)
        self.assertIn(sig["action"], ("long", "short", "hold"))
        self.assertGreaterEqual(sig["rr_ratio"], 1.5)
        if sig["action"] == "long":
            self.assertLess(sig["sl_price"], sig["entry_price"])
            self.assertGreater(sig["tp_price"], sig["entry_price"])

    def test_risk_guard_blocks_unsafe_and_falls_back_on_zero_balance(self) -> None:
        sig = {
            "action": "long",
            "confidence": 0.78,
            "entry_price": 54000.0,
            "sl_price": 53000.0,
            "tp_price": 56000.0,
            "rr_ratio": 2.0,
        }
        # $0 available -> PAPER_FALLBACK
        d_zero = risk_guard.validate_live_order({"available": 0.0}, [], sig, evolver.DEFAULT_POLICY, live_enabled=True)
        self.assertEqual(d_zero["mode"], "PAPER_FALLBACK")
        self.assertFalse(d_zero["approved"])

        # Leverage > 5x -> REJECTED
        bad_pol = dict(evolver.DEFAULT_POLICY, leverage=20)
        d_lev = risk_guard.validate_live_order({"available": 500.0}, [], sig, bad_pol, live_enabled=True)
        self.assertEqual(d_lev["mode"], "REJECTED")
        self.assertFalse(d_lev["approved"])

        # Halted account -> BLOCKED
        d_halt = risk_guard.validate_live_order({"available": 500.0, "tradingHalted": True}, [], sig, evolver.DEFAULT_POLICY, live_enabled=True)
        self.assertEqual(d_halt["mode"], "BLOCKED")

        # Valid funded account -> LIVE_APPROVED capped at min(policy 10, 10% of 200=20, max 50) = 10
        d_ok = risk_guard.validate_live_order(
            {"available": 200.0}, [], sig, evolver.DEFAULT_POLICY, live_enabled=True, daily_history=[]
        )
        self.assertEqual(d_ok["mode"], "LIVE_APPROVED")
        self.assertTrue(d_ok["approved"])
        self.assertEqual(d_ok["margin"], 10.0)
        self.assertEqual(d_ok["leverage"], 3)

    def test_bounded_evolution_and_paper_settlement(self) -> None:
        candles = _make_uptrend_candles()
        sig = {
            "action": "long",
            "confidence": 0.75,
            "entry_price": 54000.0,
            "sl_price": 53000.0,
            "tp_price": 55500.0,
            "rr_ratio": 1.5,
        }
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            p_ledger = tdir / "paper.json"
            pol_file = tdir / "pol.json"
            evo_file = tdir / "evo.json"
            res = evolver.settle_and_record_paper_trades(candles, sig, evolver.DEFAULT_POLICY, ledger_path=p_ledger)
            self.assertIsNotNone(res["ledger"]["open"])
            pol = evolver.evolve_strategy_policy(res["ledger"], policy_path=pol_file, evo_path=evo_file)
            self.assertEqual(pol["generation"], 1)
            evolver.verify_policy_bounds(pol)

            bad = dict(pol, leverage=50)
            with self.assertRaises(ValueError):
                evolver.verify_policy_bounds(bad)

    def test_mocked_live_cycle_submits_order_with_caps(self) -> None:
        from unittest.mock import MagicMock, patch
        from vembit_engine import __main__ as vembit_main

        candles = _make_uptrend_candles()
        mock_client = MagicMock()
        mock_client.api_key = "vbk_test"
        mock_client.get_account.return_value = {"cash": 200.0, "equity": 200.0, "available": 200.0, "unrealisedPnl": 0.0}
        mock_client.get_positions.return_value = []
        mock_client.get_ticker.return_value = {"price": candles[-1]["c"], "change24h": 2.5}
        mock_client.get_candles.return_value = candles
        mock_client.get_history.return_value = []
        mock_client.place_order.return_value = {"orderId": "ord_123", "status": "filled"}

        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            with patch.object(vembit_main, "VembitClient", return_value=mock_client):
                with patch.object(vembit_main, "DATA_DIR", tdir), patch.object(evolver, "DATA_DIR", tdir):
                    res = vembit_main.run_cycle(live_enabled=True, state_path=tdir / "state.json")

        self.assertEqual(res["execution_mode"], "LIVE_APPROVED")
        mock_client.place_order.assert_called_once()
        kwargs = mock_client.place_order.call_args.kwargs
        self.assertEqual(kwargs["symbol"], "BTCUSD")
        self.assertLessEqual(kwargs["leverage"], 5)
        self.assertLessEqual(kwargs["margin"], 50.0)
        self.assertTrue(kwargs["client_order_id"].startswith("btc_"))
        self.assertIsNotNone(kwargs["tp"])
        self.assertIsNotNone(kwargs["sl"])


if __name__ == "__main__":
    unittest.main()
