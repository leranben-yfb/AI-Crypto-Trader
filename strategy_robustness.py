"""BTC historical fee/slippage stress with transparent trade concentration.

Each cost scenario uses ONE uninterrupted replay of the unchanged research
model. Closed-trade totals are independently reconciled to the attribution.
A favorable backtest is NOT evidence of a tradable edge or account approval.
"""
from __future__ import annotations

from decimal import Decimal, InvalidOperation

from cost_sensitivity import SCENARIOS
from historical_backtest import run_backtest


def _d(value):
    try:
        v = Decimal(str(value))
    except (ValueError, TypeError, InvalidOperation) as exc:
        raise ValueError("Invalid historical paper metric") from exc
    if not v.is_finite():
        raise ValueError("Invalid historical paper metric")
    return v


def robustness_report(history: dict, *, starting_equity: str = "10000") -> dict:
    initial = _d(starting_equity)
    if initial <= 0:
        raise ValueError("Positive hypothetical starting equity required")
    scenarios = []
    for name, fee, slippage in SCENARIOS:
        result = run_backtest(history, starting_equity=str(initial),
                              fee_rate=fee, slippage_bps=slippage)
        if result.get("mode") != "OFFLINE_PAPER_BACKTEST":
            raise ValueError("Expected historical-only paper backtest")
        trades = result["trades"]
        performance = result["performance"]
        if len(trades) != int(performance["closed_trades"]):
            raise ValueError("Closed-trade count disagrees with paper performance")
        closed_net = [_d(trade["round_trip_net_pnl_usd"]) for trade in trades]
        total_closed_net = sum(closed_net, Decimal(0))
        if total_closed_net != _d(performance["closed_trade_net_pnl_usd"]):
            raise ValueError("Closed-trade net P&L did not reconcile")
        total_fees = _d(performance["total_fees_usd"])
        if total_fees < 0:
            raise ValueError("Negative estimated trading costs")
        end_equity = _d(result["simulator"]["equity_usd"])
        if end_equity <= 0:
            raise ValueError("Invalid final paper equity")
        realized = _d(performance["realized_cash_change_usd"])
        if realized != _d(result["simulator"]["realized_pnl_usd"]):
            raise ValueError("Paper realized P&L discrepancy")
        if not trades:
            best = worst = without_best = None
            gross_positive = Decimal(0)
            dominant_share = None
        else:
            best = max(closed_net)
            worst = min(closed_net)
            without_best = total_closed_net - best
            gross_positive = sum((n for n in closed_net if n > 0), Decimal(0))
            dominant_share = (max((n for n in closed_net if n > 0), default=Decimal(0))
                              / gross_positive * 100) if gross_positive > 0 else None
        scenarios.append({
            "name": name,
            "fee_rate_per_side": fee,
            "slippage_bps_per_side": slippage,
            "closed_paper_trades": len(trades),
            "has_open_position": result["simulator"]["has_position"],
            "has_pending_entry": result["simulator"]["pending"],
            "estimated_total_trading_fees_usd": str(total_fees),
            "closed_trade_net_pnl_usd": str(total_closed_net),
            "realized_cash_change_usd": str(realized),
            "mark_to_market_end_equity_usd": str(end_equity),
            "mark_to_market_change_usd": str(end_equity - initial),
            "best_closed_trade_net_usd": str(best) if best is not None else None,
            "worst_closed_trade_net_usd": str(worst) if worst is not None else None,
            "closed_trade_net_excluding_best_arithmetic_usd":
                str(without_best) if without_best is not None else None,
            "largest_winner_share_of_gross_positive_pnl_pct":
                str(dominant_share) if dominant_share is not None else None,
        })
    base = next(item for item in scenarios if item["name"] == "baseline")
    if base["has_open_position"] or base["has_pending_entry"]:
        verdict = "INCOMPLETE_OPEN_PAPER_EXPOSURE"
    elif base["closed_paper_trades"] < 30:
        verdict = "INSUFFICIENT_COMPLETED_TRADES"
    elif any(_d(item["mark_to_market_change_usd"]) <= 0
             for item in scenarios if item["name"] != "zero_cost_diagnostic"):
        verdict = "COST_STRESS_DID_NOT_REMAIN_POSITIVE"
    elif _d(base["closed_trade_net_excluding_best_arithmetic_usd"]) <= 0:
        verdict = "BEST_TRADE_DOMINATES_PAPER_NET"
    else:
        verdict = "RESEARCH_CHECKS_PASSED_NOT_VALIDATED"
    return {
        "mode": "OFFLINE_BTC_COST_AND_CONCENTRATION_RESEARCH",
        "trade_authorized": False,
        "strategy": "UNCHANGED_BTC_TREND_CONFIRM_RESEARCH_0.1",
        "hypothetical_starting_equity_usd": str(initial),
        "research_verdict": verdict,
        "scenarios": scenarios,
        "warnings": [
            "Each scenario independently replays the same past-only research candles; changed costs can change exits and future trade sequence.",
            "Subtracting the best trade is an arithmetic concentration diagnostic, NOT a valid counterfactual backtest with that trade removed.",
            "Returns include marked open positions; closed-trade net P&L and realized cash change are separate metrics.",
            "The 30-trade threshold is a preliminary research target, NOT statistically sufficient proof of strategy expectancy.",
            "Does not model actual Coinbase derivatives funding cash settlement, spread queues, liquidation or full venue/clearing costs.",
            "No profitable edge, live trade permission or independent OOS validation follows from any verdict."
        ]
    }
