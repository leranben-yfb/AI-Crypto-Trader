"""Point-in-time BTC signal funnel with chronological holdout reporting.

Diagnoses historical research SIGNALS ONLY. Uses the existing unchanged
research_signals.evaluate model, never infers missed live observations or
places trades. No Coinbase SDK, brokerage orders or paper-ledger writes.
The holdout is a descriptive temporal split, NOT proof of out-of-sample
validity if any rule was chosen after seeing this dataset.
"""
from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone

from crypto_market import BAR_SECONDS
from historical_backtest import asof_market, decode
from research_signals import evaluate

ACTIONS = ("FLAT", "WATCH_LONG", "WATCH_SHORT")
TIMEFRAMES = ("15m", "1h", "4h", "1d")


def _summarize(rows: list[dict]) -> dict:
    actions = Counter()
    reasons = Counter()
    combinations = Counter()
    quality_failures = 0
    for row in rows:
        action = row["action"]
        if action not in ACTIONS:
            raise ValueError("Unexpected research action")
        actions[action] += 1
        if not row["data_usable"]:
            quality_failures += 1
        if action == "FLAT":
            for reason in set(row["reasons"]):
                reasons[reason] += 1
        combo = row["trends"]
        if all(combo.get(tf) in ("BULL", "BEAR", "MIXED") for tf in TIMEFRAMES):
            combinations[",".join(combo[tf] for tf in TIMEFRAMES)] += 1
    return {
        "decisions": len(rows),
        "actions": {action: actions[action] for action in ACTIONS},
        "quality_gate_failures": quality_failures,
        "flat_blockers": dict(reasons.most_common()),
        "timeframe_trend_combinations": dict(combinations.most_common(20)),
        "first_decision_close_utc": rows[0]["closed_at_utc"] if rows else None,
        "last_decision_close_utc": rows[-1]["closed_at_utc"] if rows else None,
    }


def gate_study(history: dict, *, holdout_fraction: str = "0.30") -> dict:
    from decimal import Decimal, InvalidOperation
    try:
        fraction = Decimal(str(holdout_fraction))
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise ValueError("Invalid holdout fraction") from exc
    if not fraction.is_finite() or not Decimal("0.10") <= fraction <= Decimal("0.50"):
        raise ValueError("Holdout fraction must be 10%-50%")
    if history.get("product_id") != "BIP-20DEC30-CDE":
        raise ValueError("Unexpected BTC futures product")
    frames = decode(history)
    as_of = int(datetime.fromisoformat(history["as_of_utc"]).timestamp())
    research_days = int(history["research_days"])
    if not 1 <= research_days <= 21:
        raise ValueError("Invalid research day count")
    first = as_of - 86400 * research_days
    bars = [b for b in frames["15m"] if first <= b.start < as_of]
    if len(bars) < 20:
        raise ValueError("Insufficient historical 15-minute decisions")
    for a, b in zip(bars, bars[1:]):
        if b.start - a.start != BAR_SECONDS["15m"]:
            raise ValueError("Execution decision interval has missing 15-minute candles")
    rows = []
    for bar in bars:
        close_ts = bar.start + BAR_SECONDS["15m"]
        market = asof_market(frames, close_ts)
        decision = evaluate(market)
        if decision.get("trade_authorized") is not False:
            raise ValueError("Historical research model unexpectedly granted trade authority")
        trends = {
            tf: market["timeframes"][tf]["metrics"].get("trend")
            for tf in TIMEFRAMES
        }
        rows.append({
            "closed_at_utc": datetime.fromtimestamp(close_ts, timezone.utc).isoformat(),
            "action": decision["action"],
            "reasons": decision["reasons"],
            "data_usable": market["data_usable_for_research"],
            "trends": trends,
        })
    split = len(rows) - int(len(rows) * fraction)
    if split <= 0 or split >= len(rows):
        raise ValueError("No chronological holdout")
    return {
        "mode": "OFFLINE_HISTORICAL_SIGNAL_GATE_STUDY",
        "trade_authorized": False,
        "model": "BTC_TREND_CONFIRM_RESEARCH_0.1",
        "product_id": history["product_id"],
        "research_days": research_days,
        "chronological_holdout_fraction": str(fraction),
        "full_history": _summarize(rows),
        "earlier_segment": _summarize(rows[:split]),
        "later_segment": _summarize(rows[split:]),
        "limitations": [
            "Exact existing model; no thresholds modified and no alternative strategy selected.",
            "Each timestamp sees only candles completed by that timestamp, including higher timeframes.",
            "Chronological split is descriptive; earlier model design may have used overlapping history.",
            "No fill simulation, independent trading edge, venue funding cash settlement or actual Coinbase liquidation costs.",
            "Historical candles are NOT a substitute for live observations or paper fills."
        ],
    }
