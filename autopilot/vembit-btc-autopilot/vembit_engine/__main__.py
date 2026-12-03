"""CLI entrypoint for Vembit BTCUSD Live Autopilot & Bounded MLOps Engine."""

from __future__ import annotations

import argparse
import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict

from vembit_engine.client import VembitClient
from vembit_engine.evolver import (
    DATA_DIR,
    evolve_strategy_policy,
    load_policy,
    settle_and_record_paper_trades,
)
from vembit_engine.risk_guard import (
    HARD_MAX_DAILY_LOSS_USD,
    HARD_MAX_LEVERAGE,
    HARD_MAX_MARGIN_USD,
    HARD_MAX_ORDERS_PER_DAY,
    validate_live_order,
)
from vembit_engine.strategy import evaluate_signal

KST = timezone(timedelta(hours=9))


def _warn(msg: str) -> None:
    """GitHub Actions warning annotation (plain text, no secrets)."""
    print(f"::warning title=vembit::{msg}")


def public_state(state: Dict[str, Any]) -> Dict[str, Any]:
    """Recording filter (H-04b): never persist account identity or balances."""
    clean = dict(state)
    clean.pop("account", None)
    clean.pop("live_order_result", None)
    return clean


def run_cycle(live_enabled: bool = False, state_path: Path | None = None) -> Dict[str, Any]:
    client = VembitClient()
    if not client.api_key:
        raise RuntimeError("VEMBIT_API_KEY environment variable is required")

    account = client.get_account()
    positions = client.get_positions()
    ticker = client.get_ticker("BTCUSD")
    candles = client.get_candles("BTCUSD", interval="1h", limit=100)

    policy = load_policy()
    signal = evaluate_signal(candles, policy)
    daily_history = None
    if live_enabled:
        try:
            daily_history = client.get_history(limit=50)
        except Exception as exc:  # noqa: BLE001 - fail closed on any history error
            _warn(f"daily history fetch failed ({type(exc).__name__}); live trading forbidden this run")
            daily_history = None
    decision = validate_live_order(
        account, positions, signal, policy, live_enabled=live_enabled, daily_history=daily_history
    )
    if live_enabled and decision["mode"] == "REJECTED":
        _warn(decision["reason"])

    live_order_result = None
    if decision["mode"] == "LIVE_APPROVED" and decision.get("approved"):
        ts_id = datetime.now(timezone.utc).strftime("btc_%Y%m%d_%H%M%S")
        live_order_result = client.place_order(
            symbol=decision["symbol"],
            side=decision["side"],
            margin=decision["margin"],
            leverage=decision["leverage"],
            tp=decision["tp"],
            sl=decision["sl"],
            client_order_id=ts_id,
        )

    paper_res = settle_and_record_paper_trades(candles, signal, policy)
    evolved_policy = evolve_strategy_policy(paper_res["ledger"])

    now_utc = datetime.now(timezone.utc)
    now_kst = now_utc.astimezone(KST)

    state = {
        "platform": "Vembit",
        "symbol": "BTCUSD",
        "updated_at_utc": now_utc.isoformat(timespec="seconds"),
        "updated_at_kst": now_kst.isoformat(timespec="seconds"),
        "live_enabled_flag": live_enabled,
        "execution_mode": decision["mode"],
        "execution_reason": decision["reason"],
        "live_order_result": live_order_result,
        "account_ok": not bool(account.get("tradingHalted")),
        "account": {
            "cash": float(account.get("cash") or 0.0),
            "equity": float(account.get("equity") or 0.0),
            "available": float(account.get("available") or 0.0),
            "unrealisedPnl": float(account.get("unrealisedPnl") or 0.0),
            "marginMode": account.get("marginMode") or "cross",
            "openPositions": int(account.get("openPositions") or len(positions)),
            "tradingHalted": bool(account.get("tradingHalted")),
        },
        "ticker": {
            "price": float(ticker.get("price") or signal.get("entry_price") or 0.0),
            "change24h": float(ticker.get("change24h") or 0.0),
            "high24h": float(ticker.get("high24h") or 0.0),
            "low24h": float(ticker.get("low24h") or 0.0),
            "recent_closes": [round(float(c["c"]), 2) for c in candles[-24:]],
        },
        "signal": signal,
        "risk_limits": {
            "hard_max_leverage": HARD_MAX_LEVERAGE,
            "hard_max_margin_usd": HARD_MAX_MARGIN_USD,
            "hard_max_daily_loss_usd": HARD_MAX_DAILY_LOSS_USD,
            "hard_max_orders_per_day": HARD_MAX_ORDERS_PER_DAY,
            "policy_leverage": evolved_policy["leverage"],
            "policy_margin_usd": evolved_policy["margin_usd"],
            "sl_tp_mandatory": True,
        },
        "paper_stats": {
            "wins": int(paper_res["ledger"].get("wins", 0)),
            "losses": int(paper_res["ledger"].get("losses", 0)),
            "total_pnl_pct": float(paper_res["ledger"].get("total_pnl_pct", 0.0)),
            "open_paper": paper_res["ledger"].get("open"),
        },
        "policy": evolved_policy,
    }

    out_path = state_path or (DATA_DIR / "vembit_state.json")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(public_state(state), ensure_ascii=False, indent=2), encoding="utf-8")
    return state


def main() -> None:
    parser = argparse.ArgumentParser(description="Vembit BTCUSD Autopilot CLI")
    parser.add_argument("cmd", choices=["run", "status"], default="run", nargs="?")
    args = parser.parse_args()

    if args.cmd == "status":
        state_file = DATA_DIR / "vembit_state.json"
        if state_file.exists():
            print(state_file.read_text(encoding="utf-8"))
        else:
            print(json.dumps({"ok": False, "error": "No vembit_state.json yet"}))
        return

    live_flag = os.getenv("VEMBIT_LIVE_ENABLED", "false").strip().lower() in ("1", "true", "yes")
    res = run_cycle(live_enabled=live_flag)
    print(
        json.dumps(
            {
                "ok": True,
                "symbol": res["symbol"],
                "price": res["ticker"]["price"],
                "execution_mode": res["execution_mode"],
                "execution_reason": res["execution_reason"],
                "signal_action": res["signal"]["action"],
                "signal_confidence": res["signal"]["confidence"],
                "generation": res["policy"]["generation"],
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
