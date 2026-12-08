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
from vembit_engine.risk_guard import HARD_MAX_LEVERAGE, HARD_MAX_MARGIN_USD, validate_live_order
from vembit_engine.strategy import evaluate_signal

KST = timezone(timedelta(hours=9))


def run_cycle(live_enabled: bool = False, state_path: Path | None = None, data_dir: Path | None = None) -> Dict[str, Any]:
    client = VembitClient()
    if not client.api_key:
        raise RuntimeError("VEMBIT_API_KEY environment variable is required")

    account = client.get_account()
    positions = client.get_positions()
    ticker = client.get_ticker("BTCUSD")
    candles = client.get_candles("BTCUSD", interval="1h", limit=100)

    base_dir = data_dir or DATA_DIR
    policy_path = base_dir / "vembit_policy.json"
    ledger_path = base_dir / "paper_ledger.json"
    evo_path = base_dir / "vembit_evolution_ledger.json"

    policy = load_policy(policy_path)
    existing_ledger = None
    if ledger_path.exists():
        try:
            existing_ledger = json.loads(ledger_path.read_text(encoding="utf-8"))
        except Exception:
            existing_ledger = None

    signal = evaluate_signal(candles, policy)
    decision = validate_live_order(account, positions, signal, policy, live_enabled=live_enabled, paper_ledger=existing_ledger)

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

    paper_res = settle_and_record_paper_trades(candles, signal, policy, ledger_path=ledger_path)
    evolved_policy = evolve_strategy_policy(
        paper_res["ledger"],
        policy_path=policy_path,
        evo_path=evo_path,
        settled_this_cycle=bool(paper_res["settled"]),
    )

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
        "account": {
            "cash": float(account.get("cash") or 0.0),
            "equity": float(account.get("equity") or 0.0),
            "available": float(account.get("available") or 0.0),
            "unrealisedPnl": float(account.get("unrealisedPnl") or 0.0),
            "marginMode": account.get("marginMode") or "cross",
            "openPositions": int(account.get("openPositions") or len(positions)),
            "tradingHalted": bool(account.get("tradingHalted")),
            "apiKeyName": (account.get("apiKey") or {}).get("name") or "",
            "scopes": (account.get("apiKey") or {}).get("scopes") or [],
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

    out_path = state_path or (base_dir / "vembit_state.json")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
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
