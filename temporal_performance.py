"""Research-only time-split P&L on ONE continuous BTC paper replay.

The model and its rules are FIXED, not trained. The earlier/later split is a
descriptive chronology, NOT an untouched OOS experiment. Positions and
hypothetical cash carry across the split boundary without resetting.
No Coinbase SDK, live order APIs, account reads or private credentials.
"""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation

from historical_backtest import run_backtest

STEP = 900


def _num(value, *, positive=False):
    try:
        number = Decimal(str(value))
    except (ValueError, TypeError, InvalidOperation) as exc:
        raise ValueError("Invalid paper performance metric") from exc
    if not number.is_finite() or (positive and number <= 0):
        raise ValueError("Invalid paper performance metric")
    return number


def _iso(value: int) -> str:
    return datetime.fromtimestamp(value, timezone.utc).isoformat()


def chronological_performance(payload: dict, *,
                              starting_equity: str = "10000",
                              fee_rate: str = "0.001",
                              slippage_bps: str = "5",
                              later_fraction: str = "0.30",
                              research_evaluator=None) -> dict:
    """One uninterrupted paper replay; attribute closed-bar MTM by time."""
    try:
        fraction = _num(later_fraction)
    except ValueError as exc:
        raise ValueError("Invalid later segment fraction") from exc
    if not Decimal("0.10") <= fraction <= Decimal("0.50"):
        raise ValueError("Later segment must cover 10% through 50%")
    initial = _num(starting_equity, positive=True)
    report = run_backtest(payload, starting_equity=str(initial),
                          fee_rate=fee_rate, slippage_bps=slippage_bps,
                          research_evaluator=research_evaluator)
    curve = report["equity_curve"]
    if len(curve) < 20:
        raise ValueError("Not enough closed-bar equity observations")
    ends = [int(item["timestamp"]) for item in curve]
    if any(left % STEP or right != left + STEP for left, right in zip(ends, ends[1:])):
        raise ValueError("Missing or duplicate equity timeline candle")
    split = len(curve) - int(len(curve) * fraction)
    if split <= 0 or split >= len(curve):
        raise ValueError("Invalid temporal split")
    boundary = ends[split-1]
    final_equity = _num(report["simulator"]["equity_usd"])
    if _num(curve[-1]["equity_usd"]) != final_equity:
        raise ValueError("Backtest ending equity failed reconciliation")
    journal = report["journal"]

    def segment(items, start_equity, *, first, last):
        ending = _num(items[-1]["equity_usd"])
        if any(_num(row["equity_usd"]) <= 0 for row in items):
            raise ValueError("Non-positive close-bar paper equity")
        # Trade events have their time at the bar OPEN. Attribute to the
        # 15m candle CLOSE where the fill was simulated and reported.
        fills = [e for e in journal
                 if e.get("type") in ("ENTRY", "EXIT")
                 and first <= int(e["time"]) + STEP <= last]
        peak = start_equity
        max_dd = Decimal(0)
        for row in items:
            equity = _num(row["equity_usd"])
            peak = max(peak, equity)
            max_dd = max(max_dd, peak - equity)
        return {
            "first_bar_close_utc": _iso(first),
            "last_bar_close_utc": _iso(last),
            "closed_15m_bars": len(items),
            "starting_equity_usd": str(start_equity),
            "ending_equity_usd": str(ending),
            "mark_to_market_pnl_usd": str(ending-start_equity),
            "mark_to_market_return_pct": str((ending/start_equity - 1)*100),
            "max_closed_bar_drawdown_usd": str(max_dd),
            "new_paper_entries": sum(e["type"]=="ENTRY" for e in fills),
            "closed_paper_trades": sum(e["type"]=="EXIT" for e in fills),
            "open_position_at_end": bool(items[-1]["has_position"])
        }

    earlier = segment(curve[:split], initial, first=ends[0], last=boundary)
    later = segment(curve[split:], _num(earlier["ending_equity_usd"]),
                    first=ends[split], last=ends[-1])
    combined_pnl = _num(earlier["mark_to_market_pnl_usd"]) + _num(later["mark_to_market_pnl_usd"])
    if combined_pnl != final_equity - initial:
        raise ValueError("Temporal attribution P&L did not reconcile")
    total_exits = earlier["closed_paper_trades"] + later["closed_paper_trades"]
    if total_exits != int(report["performance"]["closed_trades"]):
        raise ValueError("Temporal trade attribution failed reconciliation")

    return {
        "mode": "OFFLINE_CONTINUOUS_PAPER_TEMPORAL_ATTRIBUTION",
        "trade_authorized": False,
        "research_days": report["research_days"],
        "model_parameters": "UNCHANGED",
        "research_model_ids": report.get("research_model_ids", []),
        "later_fraction_requested": str(fraction),
        "boundary_last_earlier_bar_close_utc": _iso(boundary),
        "earlier_segment": earlier,
        "later_segment": later,
        "whole_replay": {
            "closed_15m_bars": len(curve),
            "starting_equity_usd": str(initial),
            "ending_equity_usd": str(final_equity),
            "mark_to_market_pnl_usd": str(final_equity - initial),
            "closed_paper_trades": total_exits,
            "has_open_position_at_end": report["simulator"]["has_position"]
        },
        "cautions": [
            "A single uninterrupted historical replay; positions and equity carry across the chronological boundary.",
            "The earlier segment is NOT a model-training period and later segment is NOT an untouched OOS evaluation.",
            "Segment P&L includes MTM of positions crossing the boundary; closed trades are assigned by simulated exit candle.",
            "Backtest excludes funding, true all-in venue costs, maintenance margin, liquidation and order-book execution.",
            "A sample with few or no trades is inconclusive; model selection after seeing these results causes data-snooping bias.",
            "No brokerage order permission or guaranteed trading edge."
        ]
    }
