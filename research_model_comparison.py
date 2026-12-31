"""Fixed strict-trend vs pullback-reclaim BTC PAPER hypothesis comparison.

Both research candidates are evaluated against identical historical OHLC,
continuous simulated paper accounts and identical costs. No strategy is
automatically selected, promoted into the live monitor or authorized to trade.
Chronological later segments are descriptive, not untouched out-of-sample.
"""
from __future__ import annotations

from decimal import Decimal, InvalidOperation

from historical_backtest import run_backtest
from research_pullback import evaluate_pullback
from temporal_performance import chronological_performance


MODELS = (
    ("deployed_strict_trend", None),
    ("challenger_pullback_reclaim", evaluate_pullback),
)
COSTS = (
    ("baseline", "0.001", "5"),
    ("stress", "0.002", "20"),
)


def compare_fixed_models(history: dict, *, starting_equity: str = "10000",
                         later_fraction: str = "0.30") -> dict:
    try:
        capital = Decimal(str(starting_equity))
    except (ValueError, InvalidOperation, TypeError) as exc:
        raise ValueError("Invalid hypothetical starting equity") from exc
    if not capital.is_finite() or capital <= 0:
        raise ValueError("Positive hypothetical paper capital required")
    studies = []
    for label, evaluator in MODELS:
        scenario_rows = []
        for cost_name, fee, slippage in COSTS:
            result = run_backtest(
                history, starting_equity=str(capital),
                fee_rate=fee, slippage_bps=slippage,
                research_evaluator=evaluator)
            if result.get("trade_authorized") is not False:
                raise ValueError("Historical evaluator unexpectedly granted trading")
            p = result["performance"]
            scenario_rows.append({
                "cost_case": cost_name,
                "fee_rate_per_side": fee,
                "slippage_bps_per_side": slippage,
                "model_ids": result["research_model_ids"],
                "candidate_decisions": result["decisions"],
                "closed_paper_trades": p["closed_trades"],
                "round_trip_closed_net_pnl_usd": p["closed_trade_net_pnl_usd"],
                "hypothetical_ending_equity_usd": result["simulator"]["equity_usd"],
                "open_paper_position": result["simulator"]["has_position"],
                "pending_paper_entry": result["simulator"]["pending"],
                "estimated_entry_exit_fees_usd": p["total_fees_usd"]
            })
        chronology = chronological_performance(
            history, starting_equity=str(capital),
            later_fraction=later_fraction,
            research_evaluator=evaluator)
        studies.append({
            "candidate": label,
            "cost_scenarios": scenario_rows,
            "earlier_mark_to_market_pnl_usd":
                chronology["earlier_segment"]["mark_to_market_pnl_usd"],
            "later_mark_to_market_pnl_usd":
                chronology["later_segment"]["mark_to_market_pnl_usd"],
            "later_closed_paper_trades":
                chronology["later_segment"]["closed_paper_trades"],
            "later_has_open_position":
                chronology["later_segment"]["open_position_at_end"]
        })
    return {
        "mode": "OFFLINE_FIXED_BTC_HYPOTHESIS_COMPARISON",
        "trade_authorized": False,
        "paper_account_modified": False,
        "automatically_selected_model": None,
        "hypothetical_starting_equity_usd": str(capital),
        "studies": studies,
        "critical_limits": [
            "Challenger is a distinct RESEARCH-ONLY hypothesis, not a replacement for the running BTC strategy.",
            "No automatic strategy selection, optimization or entry threshold changes have been made.",
            "All historical tests reuse previously accessible candles; the later portion is NOT guaranteed untouched out-of-sample.",
            "A higher trade frequency, favorable P&L or lower max drawdown in a small sample does not establish a positive expected edge.",
            "Broker execution, financing, maintenance margin, liquidation and true fees are not represented faithfully.",
            "Coinbase real-order authorization remains FALSE regardless of comparison results."
        ]
    }
