"""Conservative, experimental BTC setup classifier; NEVER an order instruction.

Consumes read-only metrics from crypto_market.market_snapshot. This model's
thresholds are research hypotheses, NOT a calibrated probability or edge.
"""
from __future__ import annotations

from decimal import Decimal
from crypto_risk import size_contracts

MODEL = "BTC_TREND_CONFIRM_RESEARCH_0.1"


def evaluate(snapshot: dict, *, equity: str | None = None) -> dict:
    base = {"model": MODEL, "mode": "RESEARCH_ONLY", "action": "FLAT",
            "trade_authorized": False, "reasons": []}
    frames = snapshot.get("timeframes", {})
    required = ("15m", "1h", "4h", "1d")
    if snapshot.get("mode") != "READ_ONLY_RESEARCH" or not snapshot.get("data_usable_for_research"):
        return {**base, "reasons": ["Market snapshot unavailable or data-quality gate failed"]}
    if any(frame not in frames for frame in required):
        return {**base, "reasons": ["Required timeframe missing"]}
    if any(not frames[tf].get("quality", {}).get("ok") or
           frames[tf].get("metrics", {}).get("status") != "OK" for tf in required):
        return {**base, "reasons": ["Timeframe indicators incomplete or stale"]}

    m = {tf: frames[tf]["metrics"] for tf in required}
    main = m["4h"]["trend"]
    confirm = m["1h"]["trend"]
    tactical = m["15m"]["trend"]
    daily = m["1d"]["trend"]
    if main not in ("BULL", "BEAR"):
        return {**base, "reasons": ["4-hour trend is mixed"]}
    if confirm != main or tactical != main:
        return {**base, "reasons": ["1-hour and 15-minute trends do not confirm 4-hour direction"]}
    if daily not in (main, "MIXED"):
        return {**base, "reasons": ["Daily trend opposes setup"]}
    direction = "LONG" if main == "BULL" else "SHORT"
    try:
        price = Decimal(str(m["15m"]["close"]))
        atr = Decimal(str(m["1h"]["atr14"]))
        momentum = Decimal(str(m["1h"]["momentum20_pct"]))
    except (ValueError, KeyError, TypeError):
        return {**base, "reasons": ["Invalid price, ATR or momentum"]}
    if not (price.is_finite() and atr.is_finite() and momentum.is_finite()) or price <= 0 or atr <= 0:
        return {**base, "reasons": ["Invalid price or volatility"]}
    if (direction == "LONG" and momentum <= 0) or (direction == "SHORT" and momentum >= 0):
        return {**base, "reasons": ["Momentum does not support direction"]}

    # Volatility guard is a *hypothesis*; values are not evidence of future returns.
    atr_fraction = atr / price
    if not Decimal("0.001") <= atr_fraction <= Decimal("0.05"):
        return {**base, "reasons": ["Volatility outside research limits"]}

    # Proposed stop/target calculated from a snapshot, NOT a broker order.
    distance = atr * Decimal("1.5")
    stop = price - distance if direction == "LONG" else price + distance
    target = price + 2 * distance if direction == "LONG" else price - 2 * distance
    if stop <= 0 or target <= 0:
        return {**base, "reasons": ["Invalid price geometry"]}
    proposal = {**base, "action": "WATCH_" + direction,
                "reasons": ["4h/1h/15m align; daily does not contradict",
                            "1h momentum confirms; hypothetical ATR stop and 2R target"],
                "reference_price": str(price), "hypothetical_stop": str(stop),
                "hypothetical_target": str(target), "hypothetical_reward_risk": "2.0"}
    if equity is not None:
        proposal["research_contract_sizing"] = size_contracts(
            equity=equity, entry=str(price), stop=str(stop))
        if not proposal["research_contract_sizing"]["can_size"]:
            proposal["action"] = "FLAT"
            proposal["reasons"].append("Cannot size one contract within research risk constraints")
    return proposal
