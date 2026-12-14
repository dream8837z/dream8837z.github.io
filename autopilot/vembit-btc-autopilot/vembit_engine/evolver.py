"""Paper trade settlement & bounded strategy self-evolution for Vembit BTCUSD."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

KST = timezone(timedelta(hours=9))
ENGINE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ENGINE_DIR / "data"

POLICY_BOUNDS = {
    "ema_fast": (5, 15),
    "ema_slow": (18, 50),
    "rsi_low": (25.0, 40.0),
    "rsi_high": (60.0, 78.0),
    "atr_sl_mult": (1.2, 3.0),
    "atr_tp_mult": (2.0, 5.0),
    "min_confidence": (0.55, 0.85),
    "leverage": (1, 5),
    "margin_usd": (1.0, 50.0),
}

ROUND_TRIP_FEE_SLIPPAGE = 0.0015

DEFAULT_POLICY = {
    "policy_version": 1,
    "generation": 0,
    "updated_at_kst": "",
    "ema_fast": 9,
    "ema_slow": 21,
    "rsi_low": 32.0,
    "rsi_high": 68.0,
    "atr_sl_mult": 2.0,
    "atr_tp_mult": 3.2,
    "min_confidence": 0.65,
    "leverage": 2,
    "margin_usd": 10.0,
    "last_rationale": "보수적 BTCUSD 추세 추종 시드 (EMA50 필터 + 2x 레버리지)",
}


def load_policy(policy_path: Optional[Path] = None) -> Dict[str, Any]:
    path = policy_path or (DATA_DIR / "vembit_policy.json")
    if path.exists():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            merged = dict(DEFAULT_POLICY)
            merged.update(data)
            return merged
        except Exception:
            pass
    return dict(DEFAULT_POLICY)


def verify_policy_bounds(policy: Dict[str, Any]) -> None:
    """Verification Gate: reject out-of-bounds strategy or leverage parameters."""
    for k, (lo, hi) in POLICY_BOUNDS.items():
        val = policy.get(k)
        if val is None or not (lo <= val <= hi):
            raise ValueError(f"Vembit policy {k}={val} out of bounds [{lo}, {hi}]")
    if int(policy["ema_fast"]) >= int(policy["ema_slow"]):
        raise ValueError("ema_fast must be strictly less than ema_slow")
    if float(policy["atr_tp_mult"]) <= float(policy["atr_sl_mult"]):
        raise ValueError("atr_tp_mult must exceed atr_sl_mult")


def settle_and_record_paper_trades(
    candles: List[Dict[str, Any]],
    signal: Dict[str, Any],
    policy: Dict[str, Any],
    ledger_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """Settle open paper positions against latest candles and open a new paper trade on valid signal."""
    p_file = ledger_path or (DATA_DIR / "paper_ledger.json")
    ledger: Dict[str, Any] = {"open": None, "closed": [], "wins": 0, "losses": 0, "total_pnl_pct": 0.0}
    if p_file.exists():
        try:
            ledger = json.loads(p_file.read_text(encoding="utf-8"))
        except Exception:
            pass

    latest = candles[-1] if candles else {}
    high_p = float(latest.get("h") or signal.get("entry_price") or 0.0)
    low_p = float(latest.get("l") or signal.get("entry_price") or 0.0)
    close_p = float(latest.get("c") or signal.get("entry_price") or 0.0)
    now_kst = datetime.now(KST).isoformat(timespec="seconds")

    settled_trade = None
    open_pos = ledger.get("open")
    if isinstance(open_pos, dict):
        side = open_pos["side"]
        entry = float(open_pos["entry_price"])
        sl = float(open_pos["sl_price"])
        tp = float(open_pos["tp_price"])
        lev = int(open_pos.get("leverage", 2))
        exit_price = None
        outcome = None

        if side == "long":
            if low_p <= sl:
                exit_price, outcome = sl, "SL_HIT"
            elif high_p >= tp:
                exit_price, outcome = tp, "TP_HIT"
        elif side == "short":
            if high_p >= sl:
                exit_price, outcome = sl, "SL_HIT"
            elif low_p <= tp:
                exit_price, outcome = tp, "TP_HIT"

        age_cycles = int(open_pos.get("age_cycles", 0)) + 1
        if exit_price is None and age_cycles >= 12:
            exit_price, outcome = close_p, "TIME_EXIT"
        else:
            open_pos["age_cycles"] = age_cycles

        if exit_price is not None and entry > 0:
            raw_ret = ((exit_price - entry) / entry) * (1.0 if side == "long" else -1.0)
            net_ret = raw_ret - ROUND_TRIP_FEE_SLIPPAGE
            leveraged_ret_pct = round(net_ret * lev * 100.0, 2)
            settled_trade = {
                **open_pos,
                "exit_price": round(exit_price, 2),
                "outcome": outcome,
                "fee_slippage_pct": round(ROUND_TRIP_FEE_SLIPPAGE * lev * 100.0, 2),
                "pnl_pct": leveraged_ret_pct,
                "closed_at_kst": now_kst,
            }
            ledger.setdefault("closed", []).insert(0, settled_trade)
            ledger["closed"] = ledger["closed"][:40]
            if leveraged_ret_pct > 0:
                ledger["wins"] = int(ledger.get("wins", 0)) + 1
            else:
                ledger["losses"] = int(ledger.get("losses", 0)) + 1
            ledger["total_pnl_pct"] = round(float(ledger.get("total_pnl_pct", 0.0)) + leveraged_ret_pct, 2)
            ledger["open"] = None

    if ledger.get("open") is None and signal.get("action") in ("long", "short") and float(signal.get("confidence", 0)) >= float(policy.get("min_confidence", 0.65)):
        ledger["open"] = {
            "side": signal["action"],
            "entry_price": signal["entry_price"],
            "sl_price": signal["sl_price"],
            "tp_price": signal["tp_price"],
            "leverage": int(policy.get("leverage", 2)),
            "opened_at_kst": now_kst,
            "age_cycles": 0,
        }

    p_file.parent.mkdir(parents=True, exist_ok=True)
    p_file.write_text(json.dumps(ledger, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"ledger": ledger, "settled": settled_trade}


def evolve_strategy_policy(
    paper_ledger: Dict[str, Any],
    policy_path: Optional[Path] = None,
    evo_path: Optional[Path] = None,
    settled_this_cycle: bool = True,
) -> Dict[str, Any]:
    """Bounded self-evolution step updating EMA/SL/TP/confidence parameters from settled paper trades."""
    p_file = policy_path or (DATA_DIR / "vembit_policy.json")
    e_file = evo_path or (DATA_DIR / "vembit_evolution_ledger.json")

    current = load_policy(p_file)
    if not settled_this_cycle:
        return current

    wins = int(paper_ledger.get("wins", 0))
    losses = int(paper_ledger.get("losses", 0))
    total = wins + losses
    win_rate = round((wins / total) * 100.0, 1) if total else 0.0
    total_pnl = float(paper_ledger.get("total_pnl_pct", 0.0))

    new_pol = dict(current)
    new_pol["generation"] = int(current.get("generation", 0)) + 1
    new_pol["policy_version"] = int(current.get("policy_version", 1)) + 1
    now_kst = datetime.now(KST).isoformat(timespec="seconds")
    new_pol["updated_at_kst"] = now_kst

    if total >= 5 and (win_rate < 45.0 or total_pnl < 0):
        new_pol["min_confidence"] = round(min(0.80, float(current["min_confidence"]) + 0.02), 2)
        new_pol["atr_sl_mult"] = round(min(2.6, float(current["atr_sl_mult"]) + 0.1), 2)
        new_pol["leverage"] = max(1, int(current["leverage"]) - 1)
        rationale = (
            f"페이퍼 성과 부진(승률 {win_rate}% {wins}/{total}, 누적 {total_pnl}%) 보수화 "
            f"→ 최소 신뢰도 {new_pol['min_confidence']}, SL {new_pol['atr_sl_mult']}x, 레버리지 {new_pol['leverage']}x"
        )
    elif total >= 10 and win_rate >= 60.0 and total_pnl > 0:
        new_pol["min_confidence"] = round(max(0.62, float(current["min_confidence"]) - 0.01), 2)
        new_pol["atr_tp_mult"] = round(min(3.6, float(current["atr_tp_mult"]) + 0.1), 2)
        rationale = f"페이퍼 승률 {win_rate}%({wins}/{total}) 호조 → TP 목표 {new_pol['atr_tp_mult']}x 확장"
    else:
        rationale = (
            f"초기/안정 구간(승률 {win_rate}%, 표본 {total}건) — 안전 가드레일"
            f"({new_pol['leverage']}x, R:R {round(new_pol['atr_tp_mult']/new_pol['atr_sl_mult'], 2)}) 유지"
        )

    new_pol["last_rationale"] = rationale
    verify_policy_bounds(new_pol)

    history: List[Dict[str, Any]] = []
    if e_file.exists():
        try:
            loaded = json.loads(e_file.read_text(encoding="utf-8"))
            if isinstance(loaded, list):
                history = loaded
        except Exception:
            history = []

    history.insert(
        0,
        {
            "generation": new_pol["generation"],
            "policy_version": new_pol["policy_version"],
            "evolved_at_kst": now_kst,
            "win_rate_pct": win_rate,
            "settled_trades": total,
            "total_pnl_pct": paper_ledger.get("total_pnl_pct", 0.0),
            "rationale": rationale,
        },
    )
    history = history[:30]

    p_file.parent.mkdir(parents=True, exist_ok=True)
    p_file.write_text(json.dumps(new_pol, ensure_ascii=False, indent=2), encoding="utf-8")
    e_file.write_text(json.dumps(history, ensure_ascii=False, indent=2), encoding="utf-8")
    return new_pol
