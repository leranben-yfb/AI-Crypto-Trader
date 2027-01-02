"""Audit-oriented attribution for OFFLINE paper-trade journals.

Pairs each ENTRY with one EXIT. Entry and exit commission both count toward
round-trip net P&L. Open positions never count as realized closed trades.
This is research reporting, not a broker statement.
"""
from __future__ import annotations

from decimal import Decimal, InvalidOperation

def _d(value):
    try:
        d = Decimal(str(value))
    except (ValueError, TypeError, InvalidOperation) as exc:
        raise ValueError("Malformed numeric journal field") from exc
    if not d.is_finite():
        raise ValueError("Non-finite journal field")
    return d

def summarize_journal(journal: list[dict], starting_equity: str) -> dict:
    initial = _d(starting_equity)
    if initial <= 0:
        raise ValueError("Starting equity must be positive")
    open_trade = None
    closed = []
    totals = {"entry_fees": Decimal(0), "exit_fees": Decimal(0),
              "gross_pnl": Decimal(0), "net_pnl": Decimal(0)}
    balance = initial
    max_balance = initial
    max_drawdown = Decimal(0)
    for event in journal:
        typ = event.get("type")
        if typ == "ENTRY":
            if open_trade is not None:
                raise ValueError("Overlapping paper entries in journal")
            amount = _d(event["fee"])
            if amount < 0:
                raise ValueError("Negative commission")
            qty = int(event["contracts"])
            if qty < 1 or event["side"] not in ("LONG", "SHORT"):
                raise ValueError("Invalid entry")
            open_trade = {"time": int(event["time"]), "side": event["side"],
                          "contracts": qty, "entry_price": str(_d(event["price"])),
                          "entry_fee": amount}
            balance -= amount
            totals["entry_fees"] += amount
        elif typ == "EXIT":
            if open_trade is None:
                raise ValueError("Exit without entry")
            if event["side"] != open_trade["side"] or int(event["contracts"]) != open_trade["contracts"]:
                raise ValueError("Exit side or quantity mismatch")
            if int(event["time"]) < open_trade["time"]:
                raise ValueError("Exit precedes entry")
            gross = _d(event["gross_pnl"])
            exit_fee = _d(event["exit_fee"])
            recorded_net = _d(event["exit_net_pnl"])
            if exit_fee < 0 or recorded_net != gross - exit_fee:
                raise ValueError("Inconsistent exit P&L or fees")
            balance += recorded_net
            if "cash" in event and abs(_d(event["cash"]) - balance) > Decimal("0.00000001"):
                raise ValueError("Ledger cash disagrees with calculated P&L")
            net = gross - open_trade["entry_fee"] - exit_fee
            totals["gross_pnl"] += gross
            totals["exit_fees"] += exit_fee
            totals["net_pnl"] += net
            closed.append({
                "entry_time": open_trade["time"], "exit_time": int(event["time"]),
                "side": open_trade["side"], "contracts": open_trade["contracts"],
                "entry_price": open_trade["entry_price"], "exit_price": str(_d(event["price"])),
                "exit_reason": event.get("reason"),
                "gross_pnl_usd": str(gross),
                "entry_fee_usd": str(open_trade["entry_fee"]),
                "exit_fee_usd": str(exit_fee),
                "round_trip_net_pnl_usd": str(net)})
            max_balance = max(max_balance, balance)
            max_drawdown = max(max_drawdown, max_balance - balance)
            open_trade = None
        elif typ in ("SIGNAL", "SKIPPED"):
            continue
        else:
            raise ValueError("Unexpected journal event type")
    winners = sum(_d(t["round_trip_net_pnl_usd"]) > 0 for t in closed)
    losers = sum(_d(t["round_trip_net_pnl_usd"]) < 0 for t in closed)
    profits = sum((_d(t["round_trip_net_pnl_usd"]) for t in closed
                   if _d(t["round_trip_net_pnl_usd"]) > 0), Decimal(0))
    losses = -sum((_d(t["round_trip_net_pnl_usd"]) for t in closed
                   if _d(t["round_trip_net_pnl_usd"]) < 0), Decimal(0))
    return {
        "closed_trades": len(closed), "winners": winners, "losers": losers,
        "breakeven": len(closed) - winners - losers,
        "win_rate_pct": str(Decimal(winners) * 100 / len(closed)) if closed else None,
        "gross_pnl_usd": str(totals["gross_pnl"]),
        "entry_fees_usd": str(totals["entry_fees"]),
        "exit_fees_usd": str(totals["exit_fees"]),
        "total_fees_usd": str(totals["entry_fees"] + totals["exit_fees"]),
        "closed_trade_net_pnl_usd": str(totals["net_pnl"]),
        "realized_cash_change_usd": str(balance - initial),
        "profit_factor": str(profits / losses) if losses else None,
        "max_closed_equity_drawdown_usd": str(max_drawdown),
        "open_position": open_trade is not None,
        "open_entry_fee_usd": str(open_trade["entry_fee"]) if open_trade else None,
        "trades": closed,
        "disclaimer": "Closed-cash drawdown omits intratrade equity drawdown. Funding and liquidation not modeled."
    }
