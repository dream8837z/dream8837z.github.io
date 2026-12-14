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


def _make_healthy_uptrend_candles(n: int = 60, start: float = 40000.0):
    candles = []
    price = start
    for i in range(n):
        # 2-bar cycle (+600, -370) yielding net uptrend with pullback so RSI stays ~62 (healthy)
        delta = 600.0 if (i % 2 == 1) else -370.0
        o = price
        c = price + delta
        h = max(o, c) + 90.0
        l = min(o, c) - 90.0
        candles.append({"t": 1700000000000 + i * 3600000, "o": o, "h": h, "l": l, "c": c, "v": 1000.0})
        price = c
    return candles


class TestVembitAutopilot(unittest.TestCase):
    def test_strategy_evaluates_uptrend_with_valid_rr(self) -> None:
        candles = _make_healthy_uptrend_candles()
        sig = strategy.evaluate_signal(candles, evolver.DEFAULT_POLICY)
        self.assertEqual(sig["action"], "long")
        self.assertGreaterEqual(sig["confidence"], evolver.DEFAULT_POLICY["min_confidence"])
        self.assertGreaterEqual(sig["rr_ratio"], 1.5)
        self.assertIn("ema_50", sig["indicators"])
        self.assertLess(sig["sl_price"], sig["entry_price"])
        self.assertGreater(sig["tp_price"], sig["entry_price"])

    def test_counter_trend_rsi_extreme_blocked(self) -> None:
        parabolic_up = _make_uptrend_candles(n=60, start=40000.0, step=150.0)
        sig_up = strategy.evaluate_signal(parabolic_up, evolver.DEFAULT_POLICY)
        self.assertEqual(sig_up["indicators"]["rsi_14"], 100.0)
        self.assertEqual(sig_up["action"], "hold")
        self.assertIn("blocked by EMA trend filter", sig_up["reason"])

        parabolic_down = _make_uptrend_candles(n=60, start=60000.0, step=-150.0)
        sig_dn = strategy.evaluate_signal(parabolic_down, evolver.DEFAULT_POLICY)
        self.assertEqual(sig_dn["indicators"]["rsi_14"], 0.0)
        self.assertEqual(sig_dn["action"], "hold")
        self.assertIn("blocked by EMA trend filter", sig_dn["reason"])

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
        d_ok = risk_guard.validate_live_order({"available": 200.0}, [], sig, evolver.DEFAULT_POLICY, live_enabled=True)
        self.assertEqual(d_ok["mode"], "LIVE_APPROVED")
        self.assertTrue(d_ok["approved"])
        self.assertEqual(d_ok["margin"], 10.0)
        self.assertEqual(d_ok["leverage"], 2)

    def test_circuit_breaker_blocks_live_after_three_consecutive_losses(self) -> None:
        sig = {
            "action": "long",
            "confidence": 0.78,
            "entry_price": 54000.0,
            "sl_price": 53000.0,
            "tp_price": 56000.0,
            "rr_ratio": 2.0,
        }
        losing_ledger = {
            "closed": [{"pnl_pct": -1.5}, {"pnl_pct": -2.1}, {"pnl_pct": -0.8}, {"pnl_pct": 4.2}],
        }
        d_cb = risk_guard.validate_live_order(
            {"available": 200.0}, [], sig, evolver.DEFAULT_POLICY, live_enabled=True, paper_ledger=losing_ledger
        )
        self.assertEqual(d_cb["mode"], "CIRCUIT_BREAKER")
        self.assertFalse(d_cb["approved"])

    def test_bounded_evolution_and_paper_settlement(self) -> None:
        candles = _make_healthy_uptrend_candles()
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

    def test_fee_slippage_and_no_idle_evolution(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            p_ledger = tdir / "paper.json"
            pol_file = tdir / "pol.json"
            evo_file = tdir / "evo.json"
            pol_seed = dict(evolver.DEFAULT_POLICY, generation=1)
            pol_file.write_text(json.dumps(pol_seed), encoding="utf-8")

            p_ledger.write_text(
                json.dumps(
                    {
                        "open": {
                            "side": "long",
                            "entry_price": 50000.0,
                            "sl_price": 49000.0,
                            "tp_price": 51000.0,
                            "leverage": 2,
                            "opened_at_kst": "2026-12-08T00:00:00+09:00",
                            "age_cycles": 0,
                        },
                        "closed": [],
                        "wins": 0,
                        "losses": 0,
                        "total_pnl_pct": 0.0,
                    }
                ),
                encoding="utf-8",
            )
            candles = [{"o": 50000.0, "h": 51200.0, "l": 49800.0, "c": 51100.0, "v": 100.0}]
            hold_sig = {"action": "hold", "confidence": 0.45, "entry_price": 51100.0}
            res = evolver.settle_and_record_paper_trades(candles, hold_sig, pol_seed, ledger_path=p_ledger)
            self.assertIsNotNone(res["settled"])
            # Gross +2% * 2x = +4.00%, minus 0.15% * 2x = 0.30% => +3.70%
            self.assertEqual(res["settled"]["fee_slippage_pct"], 0.3)
            self.assertEqual(res["settled"]["pnl_pct"], 3.7)

            # Idle cycle without settlement must not bump generation
            unchanged = evolver.evolve_strategy_policy(
                res["ledger"], policy_path=pol_file, evo_path=evo_file, settled_this_cycle=False
            )
            self.assertEqual(unchanged["generation"], 1)
            self.assertFalse(evo_file.exists())

    def test_mocked_live_cycle_submits_order_with_caps_and_isolates_prod_data(self) -> None:
        from unittest.mock import MagicMock, patch
        from vembit_engine import __main__ as vembit_main

        prod_ledger = ENGINE_ROOT / "data" / "paper_ledger.json"
        prod_policy = ENGINE_ROOT / "data" / "vembit_policy.json"
        before_ledger = prod_ledger.read_bytes() if prod_ledger.exists() else None
        before_policy = prod_policy.read_bytes() if prod_policy.exists() else None

        candles = _make_healthy_uptrend_candles()
        mock_client = MagicMock()
        mock_client.api_key = "vbk_test"
        mock_client.get_account.return_value = {"cash": 200.0, "equity": 200.0, "available": 200.0, "unrealisedPnl": 0.0}
        mock_client.get_positions.return_value = []
        mock_client.get_ticker.return_value = {"price": candles[-1]["c"], "change24h": 2.5}
        mock_client.get_candles.return_value = candles
        mock_client.place_order.return_value = {"orderId": "ord_123", "status": "filled"}

        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            with patch.object(vembit_main, "VembitClient", return_value=mock_client):
                with patch.object(vembit_main, "DATA_DIR", tdir), patch.object(evolver, "DATA_DIR", tdir):
                    res = vembit_main.run_cycle(live_enabled=True, state_path=tdir / "state.json", data_dir=tdir)

        self.assertEqual(res["execution_mode"], "LIVE_APPROVED")
        mock_client.place_order.assert_called_once()
        kwargs = mock_client.place_order.call_args.kwargs
        self.assertEqual(kwargs["symbol"], "BTCUSD")
        self.assertEqual(kwargs["side"], "long")
        self.assertLessEqual(kwargs["leverage"], 5)
        self.assertLessEqual(kwargs["margin"], 50.0)
        self.assertTrue(kwargs["client_order_id"].startswith("btc_"))
        self.assertIsNotNone(kwargs["tp"])
        self.assertIsNotNone(kwargs["sl"])

        if before_ledger is not None:
            self.assertEqual(prod_ledger.read_bytes(), before_ledger)
        if before_policy is not None:
            self.assertEqual(prod_policy.read_bytes(), before_policy)


if __name__ == "__main__":
    unittest.main()
