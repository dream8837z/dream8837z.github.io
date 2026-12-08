"""EMA + RSI + ATR BTCUSD quantitative signal engine."""

from __future__ import annotations

from typing import Any, Dict, List


def _ema(values: List[float], period: int) -> List[float]:
    if not values:
        return []
    k = 2.0 / (period + 1)
    out = [values[0]]
    for v in values[1:]:
        out.append((v * k) + (out[-1] * (1.0 - k)))
    return out


def _rsi(closes: List[float], period: int = 14) -> float:
    if len(closes) < period + 1:
        return 50.0
    gains: List[float] = []
    losses: List[float] = []
    for i in range(-period, 0):
        diff = closes[i] - closes[i - 1]
        gains.append(max(diff, 0.0))
        losses.append(max(-diff, 0.0))
    avg_gain = sum(gains) / period
    avg_loss = sum(losses) / period
    if avg_loss == 0:
        return 100.0 if avg_gain > 0 else 50.0
    rs = avg_gain / avg_loss
    return round(100.0 - (100.0 / (1.0 + rs)), 2)


def _atr(candles: List[Dict[str, Any]], period: int = 14) -> float:
    if len(candles) < 2:
        return 0.0
    trs: List[float] = []
    start = max(1, len(candles) - period)
    for i in range(start, len(candles)):
        h = float(candles[i]["h"])
        l = float(candles[i]["l"])
        prev_c = float(candles[i - 1]["c"])
        tr = max(h - l, abs(h - prev_c), abs(l - prev_c))
        trs.append(tr)
    return sum(trs) / len(trs) if trs else 0.0


def evaluate_signal(candles: List[Dict[str, Any]], policy: Dict[str, Any]) -> Dict[str, Any]:
    """Compute BTCUSD directional signal, SL/TP, R:R, and confidence from OHLCV candles."""
    if len(candles) < 30:
        price = float(candles[-1]["c"]) if candles else 0.0
        return {
            "action": "hold",
            "confidence": 0.0,
            "entry_price": price,
            "sl_price": None,
            "tp_price": None,
            "rr_ratio": 0.0,
            "regime": "INSUFFICIENT_DATA",
            "indicators": {},
            "reason": "Need at least 30 candles for EMA/RSI/ATR evaluation",
        }

    closes = [float(c["c"]) for c in candles]
    price = closes[-1]
    ema_fast_p = int(policy.get("ema_fast", 9))
    ema_slow_p = int(policy.get("ema_slow", 21))
    rsi_low = float(policy.get("rsi_low", 32.0))
    rsi_high = float(policy.get("rsi_high", 68.0))
    sl_mult = float(policy.get("atr_sl_mult", 1.8))
    tp_mult = float(policy.get("atr_tp_mult", 3.0))

    fast_series = _ema(closes, ema_fast_p)
    slow_series = _ema(closes, ema_slow_p)
    ema50_series = _ema(closes, 50)
    fast_now, slow_now = fast_series[-1], slow_series[-1]
    fast_prev, slow_prev = fast_series[-2], slow_series[-2]
    ema50_now = ema50_series[-1]
    rsi_val = _rsi(closes, 14)
    atr_val = max(_atr(candles, 14), price * 0.004)

    spread_pct = ((fast_now - slow_now) / slow_now) * 100.0 if slow_now else 0.0
    if spread_pct > 0.15:
        regime = "TREND_UP"
    elif spread_pct < -0.15:
        regime = "TREND_DOWN"
    else:
        regime = "RANGE"

    action = "hold"
    confidence = 0.45
    reason = "Neutral consolidation — awaiting high-conviction setup"

    crossed_up = fast_prev <= slow_prev and fast_now > slow_now
    crossed_down = fast_prev >= slow_prev and fast_now < slow_now

    if regime == "TREND_UP" and price > ema50_now and 45.0 <= rsi_val <= rsi_high:
        action = "long"
        confidence = min(0.90, 0.58 + (0.08 if crossed_up else 0.0) + min(0.18, abs(spread_pct) * 0.08))
        reason = f"Bullish EMA({ema_fast_p}/{ema_slow_p}/50) alignment with healthy RSI {rsi_val}"
    elif regime == "TREND_DOWN" and price < ema50_now and rsi_low <= rsi_val <= 55.0:
        action = "short"
        confidence = min(0.90, 0.58 + (0.08 if crossed_down else 0.0) + min(0.18, abs(spread_pct) * 0.08))
        reason = f"Bearish EMA({ema_fast_p}/{ema_slow_p}/50) alignment with RSI {rsi_val}"
    elif rsi_val <= rsi_low:
        action = "hold"
        confidence = 0.45
        reason = f"Counter-trend oversold RSI ({rsi_val}) blocked by EMA trend filter"
    elif rsi_val >= rsi_high:
        action = "hold"
        confidence = 0.45
        reason = f"Counter-trend overbought RSI ({rsi_val}) blocked by EMA trend filter"

    sl_dist = atr_val * sl_mult
    tp_dist = atr_val * tp_mult
    rr_ratio = round(tp_dist / sl_dist, 2) if sl_dist > 0 else 0.0

    sl_price = None
    tp_price = None
    if action == "long":
        sl_price = round(price - sl_dist, 2)
        tp_price = round(price + tp_dist, 2)
    elif action == "short":
        sl_price = round(price + sl_dist, 2)
        tp_price = round(price - tp_dist, 2)

    return {
        "action": action,
        "confidence": round(confidence, 3),
        "entry_price": round(price, 2),
        "sl_price": sl_price,
        "tp_price": tp_price,
        "rr_ratio": rr_ratio,
        "regime": regime,
        "indicators": {
            "ema_fast": round(fast_now, 2),
            "ema_slow": round(slow_now, 2),
            "ema_50": round(ema50_now, 2),
            "rsi_14": rsi_val,
            "atr_14": round(atr_val, 2),
            "ema_spread_pct": round(spread_pct, 3),
        },
        "reason": reason,
    }
