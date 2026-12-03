"""Unbypassable hard risk guardrails for Vembit BTCUSD live execution."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

HARD_MAX_LEVERAGE = 5
HARD_MAX_MARGIN_USD = 50.0
HARD_MIN_MARGIN_USD = 1.0
HARD_MAX_OPEN_POSITIONS = 1
HARD_MIN_RR = 1.5
HARD_MAX_BALANCE_ALLOC_PCT = 0.10
# Daily hard caps (H-04a). Module constants on purpose: they live outside the policy JSON,
# the evolver never reads or writes them, and no policy key can override them.
HARD_MAX_DAILY_LOSS_USD = 10.0
HARD_MAX_ORDERS_PER_DAY = 4

_TS_KEYS = ("time", "timestamp", "ts", "createdAt", "created_at", "closedAt", "closed_at", "openedAt")
_PNL_KEYS = ("realizedPnl", "realisedPnl", "pnl", "realized_pnl", "profit")


def _parse_ts(raw: Any) -> Optional[datetime]:
    if raw is None or isinstance(raw, bool):
        return None
    if isinstance(raw, (int, float)):
        val = float(raw)
        if val > 1e12:  # epoch milliseconds
            val /= 1000.0
        return datetime.fromtimestamp(val, tz=timezone.utc)
    if isinstance(raw, str) and raw.strip():
        txt = raw.strip().replace("Z", "+00:00")
        try:
            dt = datetime.fromisoformat(txt)
        except ValueError:
            return None
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    return None


def compute_daily_usage(history: Any, now: Optional[datetime] = None) -> Optional[Dict[str, float]]:
    """Recompute today's (UTC) order count and realised PnL from exchange history.

    Returns None when the history is missing or does not match the expected schema
    (fail-closed: the caller must then forbid live trading).
    """
    if not isinstance(history, list):
        return None
    today = (now or datetime.now(timezone.utc)).astimezone(timezone.utc).date()
    orders = 0
    pnl = 0.0
    for item in history:
        if not isinstance(item, dict):
            return None
        ts = None
        for key in _TS_KEYS:
            if key in item:
                ts = _parse_ts(item.get(key))
                break
        if ts is None:
            return None
        if ts.astimezone(timezone.utc).date() != today:
            continue
        orders += 1
        for key in _PNL_KEYS:
            if key in item and item.get(key) is not None:
                try:
                    pnl += float(item.get(key))
                except (TypeError, ValueError):
                    return None
                break
    return {"orders_today": float(orders), "pnl_today_usd": round(pnl, 2)}


def check_daily_limits(history: Any, now: Optional[datetime] = None) -> Dict[str, Any]:
    """Hard daily caps that no policy can bypass. Unknown history => REJECTED."""
    usage = compute_daily_usage(history, now=now)
    if usage is None:
        return {
            "ok": False,
            "mode": "REJECTED",
            "reason": "Exchange daily history unavailable or schema mismatch - live trading forbidden (paper only)",
        }
    if usage["orders_today"] >= HARD_MAX_ORDERS_PER_DAY:
        return {
            "ok": False,
            "mode": "REJECTED",
            "reason": f"Daily order cap reached ({int(usage['orders_today'])}/{HARD_MAX_ORDERS_PER_DAY})",
            **usage,
        }
    if usage["pnl_today_usd"] <= -HARD_MAX_DAILY_LOSS_USD:
        return {
            "ok": False,
            "mode": "REJECTED",
            "reason": f"Daily loss cap reached (${usage['pnl_today_usd']:.2f} <= -${HARD_MAX_DAILY_LOSS_USD:.2f})",
            **usage,
        }
    return {"ok": True, "mode": "OK", "reason": "within daily caps", **usage}


def validate_live_order(
    account: Dict[str, Any],
    positions: List[Dict[str, Any]],
    signal: Dict[str, Any],
    policy: Dict[str, Any],
    live_enabled: bool,
    daily_history: Any = None,
    now: Optional[datetime] = None,
) -> Dict[str, Any]:
    """Validate whether a live order may execute or must safely degrade to paper learning."""
    if account.get("tradingHalted") or account.get("apiTradingHalted"):
        return {"mode": "BLOCKED", "approved": False, "reason": "Vembit tradingHalted / apiTradingHalted active"}

    action = signal.get("action") or "hold"
    if action not in ("long", "short"):
        return {"mode": "HOLD", "approved": False, "reason": signal.get("reason") or "Signal is hold"}

    min_conf = float(policy.get("min_confidence", 0.62))
    conf = float(signal.get("confidence", 0.0))
    if conf < min_conf:
        return {"mode": "HOLD", "approved": False, "reason": f"Confidence {conf:.2f} below min_confidence {min_conf:.2f}"}

    leverage = int(policy.get("leverage", 3))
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

    # Hard daily caps are evaluated last, right before approval, on every live run.
    daily = check_daily_limits(daily_history, now=now)
    if not daily["ok"]:
        return {"mode": "REJECTED", "approved": False, "reason": daily["reason"]}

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
