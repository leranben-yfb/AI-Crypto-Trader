"""Continuous day-by-day paper account report, using ONE uninterrupted replay.

Unlike independent daily_folds, this never resets positions, cash, or cooldown
at 24-hour boundaries. Only closed 15m-bar marks are observed: intrabar risk
and liquidations are outside the model.
"""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from historical_backtest import run_backtest

SECONDS_DAY = 86400
SECONDS_BAR = 900


def _utc(timestamp: int) -> str:
    return datetime.fromtimestamp(timestamp, tz=timezone.utc).isoformat()


def continuous_days(payload: dict, *, starting_equity: str = "10000",
                    fee_rate: str = "0.001", slippage_bps: str = "5") -> dict:
    result = run_backtest(payload, starting_equity=starting_equity,
                          fee_rate=fee_rate, slippage_bps=slippage_bps)
    curve = result["equity_curve"]
    if not curve:
        raise ValueError("No completed bar equity observations")
    initial = Decimal(starting_equity)
    as_of = int(datetime.fromisoformat(payload["as_of_utc"]).timestamp())
    end = as_of - as_of % SECONDS_BAR
    days = int(payload["research_days"])
    start = end - days * SECONDS_DAY
    if not 1 <= days <= 21 or initial <= 0 or not initial.is_finite():
        raise ValueError("Invalid continuous reporting window")
    if any(int(a["timestamp"]) >= int(b["timestamp"]) for a, b in zip(curve, curve[1:])):
        raise ValueError("Non-increasing equity timestamps")

    windows = []
    previous_equity = initial
    running_peak = initial
    max_close_to_close_drawdown = Decimal("0")
    for day in range(days):
        day_start = start + day * SECONDS_DAY
        day_end = day_start + SECONDS_DAY
        marks = [p for p in curve if day_start < int(p["timestamp"]) <= day_end]
        if not marks:
            raise ValueError("Missing daily equity marks")
        for point in marks:
            value = Decimal(point["equity_usd"])
            if not value.is_finite():
                raise ValueError("Non-finite equity observation")
            running_peak = max(running_peak, value)
            max_close_to_close_drawdown = max(max_close_to_close_drawdown, running_peak - value)
        close_equity = Decimal(marks[-1]["equity_usd"])
        window_events = [e for e in result["journal"]
                         if e["type"] in ("ENTRY", "EXIT")
                         and day_start < int(e["time"]) + SECONDS_BAR <= day_end]
        closed = [e for e in window_events if e["type"] == "EXIT"]
        windows.append({
            "start_utc": _utc(day_start), "end_utc": _utc(day_end),
            "observed_candles": len(marks),
            "expected_candles": SECONDS_DAY // SECONDS_BAR,
            "complete_candle_coverage": len(marks) == SECONDS_DAY // SECONDS_BAR,
            "opening_equity_usd": str(previous_equity),
            "closing_equity_usd": str(close_equity),
            "mark_to_market_change_usd": str(close_equity - previous_equity),
            "mark_to_market_return_pct": str((close_equity / previous_equity - 1) * 100),
            "new_entries": sum(e["type"] == "ENTRY" for e in window_events),
            "closed_trades": len(closed),
            "position_open_at_end": bool(marks[-1]["has_position"])
        })
        previous_equity = close_equity

    ending = Decimal(result["simulator"]["equity_usd"])
    if previous_equity != ending:
        raise ValueError("Daily equity totals do not reconcile with full backtest")
    return {
        "mode": "OFFLINE_CONTINUOUS_PAPER_DAILY_REPORT",
        "research_days": days,
        "start_equity_usd": str(initial),
        "end_equity_usd": str(ending),
        "total_mark_to_market_change_usd": str(ending - initial),
        "closed_bar_max_drawdown_usd": str(max_close_to_close_drawdown),
        "full_run_closed_trades": result["performance"]["closed_trades"],
        "windows": windows,
        "limitations": [
            "One uninterrupted paper replay; closed-candle mark-to-market only.",
            "The first daily slice can contain fewer than 96 bars when original data starts mid-window.",
            "No intrabar equity path, funding, liquidation, true venue charges or order book effects.",
            "Not out-of-sample, investment advice, or validated performance."
        ]
    }
