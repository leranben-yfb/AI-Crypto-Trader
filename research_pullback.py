"""Experimental BTC 4H/1H trend + 15m pullback reclaim candidate.

STRICTLY historical/offline research. This is a separate, predeclared
hypothesis; NEVER wired to the live shadow journal or persistent paper
account. A pullback is not automatically a good entry or profitable edge.
"""
from __future__ import annotations

from decimal import Decimal, InvalidOperation

MODEL = "BTC_PULLBACK_RECLAIM_RESEARCH_0.1"
FRAMES = ("15m", "1h", "4h", "1d")


def _number(value):
    try:
        d = Decimal(str(value))
    except (TypeError, ValueError, InvalidOperation) as exc:
        raise ValueError("Invalid hypothetical indicator") from exc
    if not d.is_finite():
        raise ValueError("Non-finite hypothetical indicator")
    return d


def evaluate_pullback(snapshot: dict) -> dict:
    base = {"mode": "RESEARCH_ONLY", "model": MODEL,
            "trade_authorized": False, "action": "FLAT", "reasons": []}

    def flat(reason):
        return {**base, "reasons": [reason]}

    if snapshot.get("mode") != "READ_ONLY_RESEARCH" or not snapshot.get("data_usable_for_research"):
        return flat("Unusable market data")
    frames = snapshot.get("timeframes") or {}
    if any(tf not in frames for tf in FRAMES):
        return flat("Missing timeframe")
    if any(not frames[tf].get("quality", {}).get("ok")
           or frames[tf].get("metrics", {}).get("status") != "OK"
           for tf in FRAMES):
        return flat("Incomplete historical indicators")
    m = {tf: frames[tf]["metrics"] for tf in FRAMES}
    direction = m["4h"].get("trend")
    if direction not in ("BULL", "BEAR"):
        return flat("4-hour trend is mixed")
    if m["1h"].get("trend") != direction:
        return flat("1-hour direction does not confirm 4-hour trend")
    if m["1d"].get("trend") not in (direction, "MIXED"):
        return flat("Daily direction opposes 4-hour trend")
    if m["15m"].get("trend") != "MIXED":
        return flat("15-minute pullback has not reached mixed/recovery structure")

    try:
        tactical_close = _number(m["15m"]["close"])
        sma20 = _number(m["15m"]["sma20"])
        sma50 = _number(m["15m"]["sma50"])
        hourly_atr = _number(m["1h"]["atr14"])
        hourly_momentum = _number(m["1h"]["momentum20_pct"])
    except (ValueError, KeyError):
        return flat("Invalid price, moving averages or volatility")
    if tactical_close <= 0 or sma20 <= 0 or sma50 <= 0 or hourly_atr <= 0:
        return flat("Non-positive price or volatility")
    atr_fraction = hourly_atr / tactical_close
    if not Decimal("0.001") <= atr_fraction <= Decimal("0.05"):
        return flat("Hourly ATR fraction outside fixed research limits")

    # LONG: a tactical recovery ABOVE the 15m SMA20 while SMA20 remains
    # below SMA50 (pullback's intermediate trend not yet reestablished).
    # SHORT: mirror condition below SMA20, with SMA20 still above SMA50.
    bullish = direction == "BULL"
    reclaim = tactical_close > sma20 and sma20 < sma50 if bullish else (
        tactical_close < sma20 and sma20 > sma50
    )
    if not reclaim:
        return flat("15-minute pullback has not reclaimed tactical SMA20 in trend direction")
    if (bullish and hourly_momentum <= 0) or (not bullish and hourly_momentum >= 0):
        return flat("1-hour momentum does not support dominant direction")

    distance = hourly_atr * Decimal("1.5")
    stop = tactical_close-distance if bullish else tactical_close+distance
    target = tactical_close+distance*2 if bullish else tactical_close-distance*2
    if stop <= 0 or target <= 0:
        return flat("Invalid hypothetical stop/target geometry")
    return {
        **base,
        "action": "WATCH_LONG" if bullish else "WATCH_SHORT",
        "reasons": [
            "4h/1h agree, daily does not oppose; tactical 15m SMA20 reclaim with mixed trend",
            "Fixed 1.5x 1h ATR hypothetical stop and 2R target"
        ],
        "reference_price": str(tactical_close),
        "hypothetical_stop": str(stop),
        "hypothetical_target": str(target),
        "hypothetical_reward_risk": "2.0"
    }
