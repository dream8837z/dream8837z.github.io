"""Unbypassable hard risk guardrails for Vembit BTCUSD live execution."""

from __future__ import annotations

from typing import Any, Dict, List

HARD_MAX_LEVERAGE = 5
HARD_MAX_MARGIN_USD = 50.0
HARD_MIN_MARGIN_USD = 1.0
HARD_MAX_OPEN_POSITIONS = 1
HARD_MIN_RR = 1.5
HARD_MAX_BALANCE_ALLOC_PCT = 0.10
HARD_MAX_CONSECUTIVE_LOSSES = 3


def validate_live_order(
    account: Dict[str, Any],
    positions: List[Dict[str, Any]],
    signal: Dict[str, Any],
    policy: Dict[str, Any],
    live_enabled: bool,
    paper_ledger: Dict[str, Any] | None = None,
) -> Dict[str, Any]:
    """Validate whether a live order may execute or must safely degrade to paper learning."""
    if account.get("tradingHalted") or account.get("apiTradingHalted"):
        return {"mode": "BLOCKED", "approved": False, "reason": "Vembit tradingHalted / apiTradingHalted active"}

    action = signal.get("action") or "hold"
    if action not in ("long", "short"):
        return {"mode": "HOLD", "approved": False, "reason": signal.get("reason") or "Signal is hold"}

    min_conf = float(policy.get("min_confidence", 0.65))
    conf = float(signal.get("confidence", 0.0))
    if conf < min_conf:
        return {"mode": "HOLD", "approved": False, "reason": f"Confidence {conf:.2f} below min_confidence {min_conf:.2f}"}

    leverage = int(policy.get("leverage", 2))
    if leverage < 1 or leverage > HARD_MAX_LEVERAGE:
        return {"mode": "REJECTED", "approved": False, "reason": f"Leverage {leverage}x exceeds hard cap {HARD_MAX_LEVERAGE}x"}

    sl = signal.get("sl_price")
    tp = signal.get("tp_price")
    entry = float(signal.get("entry_price") or 0.0)
    rr = float(signal.get("rr_ratio") or 0.0)
    if not sl or not tp or entry <= 0:
        return {"mode": "REJECTED", "approved": False, "reason": "Missing mandatory SL/TP or invalid entry price"}
    if action == "long" and not (sl < entry < tp):
        return {"mode": "REJECTED", "approved": False, "reason": "Invalid long SL/TP price ordering"}
    if action == "short" and not (tp < entry < sl):
        return {"mode": "REJECTED", "approved": False, "reason": "Invalid short SL/TP price ordering"}
    if rr < HARD_MIN_RR:
        return {"mode": "REJECTED", "approved": False, "reason": f"R:R {rr:.2f} below hard minimum {HARD_MIN_RR:.2f}"}

    if len(positions) >= HARD_MAX_OPEN_POSITIONS:
        return {
            "mode": "POSITION_OPEN",
            "approved": False,
            "reason": f"Open positions ({len(positions)}) already at max cap {HARD_MAX_OPEN_POSITIONS}",
        }

    if isinstance(paper_ledger, dict):
        closed = paper_ledger.get("closed") or []
        if len(closed) >= HARD_MAX_CONSECUTIVE_LOSSES and all(
            float(t.get("pnl_pct", 0.0)) <= 0 for t in closed[:HARD_MAX_CONSECUTIVE_LOSSES]
        ):
            return {
                "mode": "CIRCUIT_BREAKER",
                "approved": False,
                "reason": f"Circuit breaker: {HARD_MAX_CONSECUTIVE_LOSSES} consecutive losses",
            }

    available = float(account.get("available") or 0.0)
    if not live_enabled:
        return {
            "mode": "PAPER_FALLBACK",
            "approved": False,
            "reason": "VEMBIT_LIVE_ENABLED is false — running paper learning mode",
        }

    if available < HARD_MIN_MARGIN_USD:
        return {
            "mode": "PAPER_FALLBACK",
            "approved": False,
            "reason": f"Account available balance (${available:.2f}) below minimum margin (${HARD_MIN_MARGIN_USD:.2f}) — running paper learning mode",
        }

    req_margin = float(policy.get("margin_usd", 10.0))
    capped_by_balance = available * HARD_MAX_BALANCE_ALLOC_PCT
    final_margin = round(min(req_margin, HARD_MAX_MARGIN_USD, max(HARD_MIN_MARGIN_USD, capped_by_balance)), 2)
    if final_margin > available:
        return {
            "mode": "PAPER_FALLBACK",
            "approved": False,
            "reason": f"Available balance (${available:.2f}) insufficient for margin (${final_margin:.2f})",
        }

    return {
        "mode": "LIVE_APPROVED",
        "approved": True,
        "symbol": "BTCUSD",
        "side": action,
        "margin": final_margin,
        "leverage": leverage,
        "tp": float(tp),
        "sl": float(sl),
        "reason": f"Approved live {action} margin=${final_margin:.2f} @ {leverage}x (SL={sl}, TP={tp})",
    }
