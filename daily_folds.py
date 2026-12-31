"""Offline daily diagnostic folds from previously saved BTC futures history.

Each fold is an independent paper study with RESET hypothetical equity, not an
investable stitched equity curve, nor a true out-of-sample walk-forward test.
Past-only candle selection is delegated to historical_backtest.run_backtest.
No network, exchange, credentials, or trading API imports.
"""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

from historical_backtest import run_backtest
from cost_sensitivity import benchmark

DAY = 86400


def daily_folds(payload: dict, *, starting_equity: str = "10000",
                fee_rate: str = "0.001", slippage_bps: str = "5") -> dict:
    days = int(payload["research_days"])
    if not 2 <= days <= 21:
        raise ValueError("Daily-fold research requires 2 to 21 days")
    as_of = int(datetime.fromisoformat(payload["as_of_utc"]).timestamp())
    if as_of % 900:
        # Align backward to the last full 15m close for deterministic windows.
        as_of -= as_of % 900
    initial = Decimal(starting_equity)
    if not initial.is_finite() or initial <= 0:
        raise ValueError("Invalid paper capital")
    windows = []
    for day_index in range(days):
        end = as_of - (days - day_index - 1) * DAY
        # Run an independent one-day backtest, using only bars closed by end.
        study = dict(payload)
        study["as_of_utc"] = datetime.fromtimestamp(end, tz=timezone.utc).isoformat()
        study["research_days"] = 1
        result = run_backtest(study, starting_equity=str(initial),
                              fee_rate=fee_rate, slippage_bps=slippage_bps)
        bench = benchmark(study, str(initial))
        end_equity = Decimal(result["simulator"]["equity_usd"])
        windows.append({
            "start_utc": datetime.fromtimestamp(end - DAY, tz=timezone.utc).isoformat(),
            "end_utc": study["as_of_utc"],
            "bars_processed": result["bars_processed"],
            "decisions": result["decisions"],
            "closed_trades": result["performance"]["closed_trades"],
            "estimated_net_pnl_usd": str(end_equity - initial),
            "estimated_return_pct": str((end_equity / initial - 1) * 100),
            "has_open_position_at_window_end": result["simulator"]["has_position"],
            "btc_underlying_return_pct": bench["btc_price_return_pct"]
        })
    return {
        "mode": "OFFLINE_INDEPENDENT_DAILY_FOLDS",
        "model_selection": "UNCHANGED",
        "days": days,
        "starting_paper_equity_each_day": str(initial),
        "windows": windows,
        "warnings": [
            "Each window resets hypothetical equity and positions: never sum these as one real trading result.",
            "Open position mark-to-market is included at fold end but no forced liquidation is simulated.",
            "Not genuine out-of-sample walk-forward research: same fixed rules and a small five-day sample.",
            "Futures funding, true all-in commissions, maintenance margin and liquidation not modeled.",
            "Missing 15-minute execution candles fail the entire requested daily fold."
        ]
    }
