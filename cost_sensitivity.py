"""Offline sensitivity research for BTC futures strategy.

Every cost scenario reruns exactly the same as-of candle decisions, while
fills can differ because slippage changes execution and exits. Neither scenario
nor benchmark is evidence of future performance.
"""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

from crypto_market import BAR_SECONDS
from historical_backtest import decode, run_backtest

SCENARIOS = (
    ("zero_cost_diagnostic", "0", "0"),
    ("baseline", "0.001", "5"),
    ("higher_costs", "0.0015", "10"),
    ("stress_costs", "0.002", "20"),
)


def benchmark(payload: dict, starting_equity: str) -> dict:
    """Full-equity, fee-free BTC buy/hold price benchmark; not futures P&L."""
    initial = Decimal(str(starting_equity))
    if not initial.is_finite() or initial <= 0:
        raise ValueError("Invalid benchmark capital")
    frames = decode(payload)
    as_of = int(datetime.fromisoformat(payload["as_of_utc"]).timestamp())
    start = as_of - int(payload["research_days"]) * 86400
    bars = [b for b in frames["15m"] if start <= b.start < as_of]
    if not bars:
        raise ValueError("Missing benchmark bars")
    for prev, curr in zip(bars, bars[1:]):
        if curr.start != prev.start + BAR_SECONDS["15m"]:
            raise ValueError("Benchmark requires contiguous bars")
    first, last = bars[0].open, bars[-1].close
    return {
        "reference": "BTC underlying price change, full equity unlevered, no fees",
        "first_open": str(first), "last_close": str(last),
        "btc_price_return_pct": str((last / first - 1) * 100),
        "hypothetical_full_exposure_pnl_usd": str(initial * (last / first - 1)),
        "caveat": "Not risk-matched: strategy has limited exposure and may remain flat."
    }


def cost_sensitivity(payload: dict, *, starting_equity: str = "10000") -> dict:
    baseline = benchmark(payload, starting_equity)
    scenarios = []
    for name, fee, slippage in SCENARIOS:
        result = run_backtest(payload, starting_equity=starting_equity,
                              fee_rate=fee, slippage_bps=slippage)
        p = result["performance"]
        scenarios.append({
            "name": name, "fee_rate_per_side": fee, "slippage_bps_per_side": slippage,
            "closed_trades": p["closed_trades"],
            "win_rate_pct": p["win_rate_pct"],
            "gross_pnl_usd": p["gross_pnl_usd"],
            "total_fees_usd": p["total_fees_usd"],
            "realized_cash_change_usd": p["realized_cash_change_usd"],
            "ending_equity_usd": result["simulator"]["equity_usd"],
            "has_open_position": result["simulator"]["has_position"],
            "has_pending_entry": result["simulator"]["pending"],
            "profit_factor": p["profit_factor"]
        })
    return {"mode": "OFFLINE_RESEARCH_SENSITIVITY",
            "research_days": payload["research_days"],
            "btc_benchmark": baseline, "scenarios": scenarios,
            "warnings": [
                "Historical five-day results are not out-of-sample evidence.",
                "Cost scenarios are assumptions; actual US futures all-in fees may differ.",
                "No funding, liquidation, maintenance margin or modelled order book.",
                "Return comparison is not matched for leverage or risk exposure.",
                "No strategy parameters are optimized by these runs."
            ]}
