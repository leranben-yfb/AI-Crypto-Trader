"""Read-only audit of GENUINE forward hypothetical paper fills.

Consumes one consistent SQLite snapshot from the existing local paper ledger.
Never opens a writable database, replays historical entries, contacts Coinbase,
changes signal rules, or grants trading permission. Funding/margin/liquidation
are still UNMODELLED and cannot be represented as actual net futures returns.
"""
from __future__ import annotations

import json
import math
import sqlite3
from collections import Counter
from decimal import Decimal
from pathlib import Path
from urllib.parse import quote

from paper_analytics import summarize_journal
from persistent_paper import _load


def _read_only_uri(path: Path) -> str:
    return "file:" + quote(str(path.resolve()).replace("\\", "/"), safe="/:") + "?mode=ro"


def _win_rate_interval(wins: int, count: int) -> dict | None:
    """Wilson score interval for win frequency, not strategy expectancy."""
    if count == 0:
        return None
    z = 1.959963984540054
    rate = wins / count
    denom = 1 + z * z / count
    center = (rate + z * z / (2 * count)) / denom
    half = z * math.sqrt(rate * (1 - rate) / count +
                         z * z / (4 * count * count)) / denom
    return {"method": "Wilson score 95% (iid Bernoulli assumption)",
            "lower_pct": round(max(0, center-half) * 100, 2),
            "upper_pct": round(min(1, center+half) * 100, 2)}


def audit_forward_paper(ledger_path: Path) -> dict:
    """Compare the immutable simulated fill log to persisted hypothetical cash."""
    path = Path(ledger_path)
    if not path.is_file():
        return {"mode": "FORWARD_PAPER_FILL_AUDIT_READ_ONLY",
                "status": "NO_LEDGER", "trade_authorized": False,
                "closed_trades": 0, "notice": "No local paper-account file exists."}

    db = sqlite3.connect(_read_only_uri(path), uri=True, timeout=5)
    try:
        # One read transaction prevents seeing an inconsistent combination of
        # account state and fill events during a concurrent paper update.
        db.execute("BEGIN")
        row = db.execute("SELECT state FROM account WHERE id=1").fetchone()
        if row is None:
            raise ValueError("Missing durable hypothetical account state")
        sim, pending_eligible = _load(row[0])
        records = db.execute(
            "SELECT kind,bar_start,payload FROM events ORDER BY id").fetchall()
        db.execute("COMMIT")
    finally:
        db.close()

    fill_rows = []
    kinds = Counter()
    closed_records = []
    prior_timestamp = None
    for kind, bar_start, serialized in records:
        if kind not in {"INTENT", "ENTRY", "EXIT", "SKIPPED", "VENUE_CLOSED"}:
            raise ValueError("Unrecognized persistent paper event kind")
        if bar_start is None or type(bar_start) is not int or bar_start % 900:
            raise ValueError("Invalid persistent paper event timestamp")
        if prior_timestamp is not None and bar_start < prior_timestamp:
            raise ValueError("Paper event log timestamp moved backwards")
        prior_timestamp = bar_start
        payload = json.loads(serialized)
        if not isinstance(payload, dict):
            raise ValueError("Invalid persisted paper event payload")
        if kind == "VENUE_CLOSED" and (payload.get("type")!="VENUE_CLOSED"
            or payload.get("time")!=bar_start
            or type(payload.get("unobserved_nontradable_candles")) is not int
            or payload["unobserved_nontradable_candles"] < 1):
            raise ValueError("Invalid venue closure evidence event")
        kinds[kind] += 1
        if kind in ("ENTRY", "EXIT", "SKIPPED"):
            if payload.get("type") != kind or payload.get("time") != bar_start:
                raise ValueError("Paper fill log kind/time mismatch")
            fill_rows.append(payload)
        if kind == "EXIT":
            closed_records.append(payload)

    if len(closed_records) != len(sim.trades) or closed_records != sim.trades:
        raise ValueError("SQLite paper exit journal does not match stored closed-trade history")

    attribution = summarize_journal(fill_rows, str(sim.starting_equity))
    if attribution["closed_trades"] != len(sim.trades):
        raise ValueError("Forward closed-trade attribution mismatch")
    expected_cash = sim.starting_equity + Decimal(attribution["realized_cash_change_usd"])
    if expected_cash != sim.cash:
        raise ValueError("Forward paper cash does not reconcile to event log")
    if attribution["open_position"] != (sim.position is not None):
        raise ValueError("Open position disagrees with event log")
    if bool(sim.pending) != (pending_eligible is not None):
        raise ValueError("Paper pending eligibility disagrees with persisted intent")

    trades = attribution["trades"]
    sides = {side: {"closed_trades": 0, "closed_trade_net_pnl_usd": "0"}
             for side in ("LONG", "SHORT")}
    for side in sides:
        matches = [trade for trade in trades if trade["side"] == side]
        sides[side] = {
            "closed_trades": len(matches),
            "closed_trade_net_pnl_usd": str(sum((
                Decimal(trade["round_trip_net_pnl_usd"]) for trade in matches
            ), Decimal(0)))
        }
    wins = int(attribution["winners"])
    n = len(trades)
    return {
        "mode": "FORWARD_PAPER_FILL_AUDIT_READ_ONLY",
        "status": "NO_COMPLETED_PAPER_TRADES" if n == 0 else
                  "FORWARD_PAPER_TRADES_AUDITED_NOT_VALIDATED",
        "trade_authorized": False,
        "closed_trades": n,
        "open_paper_position": sim.position is not None,
        "pending_paper_entry": sim.pending is not None,
        "last_processed_candle_start_unix": sim.last_bar_start,
        "event_counts": dict(kinds),
        "entry_fees_usd": attribution["entry_fees_usd"],
        "exit_fees_usd": attribution["exit_fees_usd"],
        "closed_trade_net_pnl_usd": attribution["closed_trade_net_pnl_usd"],
        "realized_paper_cash_change_usd": attribution["realized_cash_change_usd"],
        "hypothetical_cash_usd": str(sim.cash),
        "hypothetical_mark_to_market_equity_usd": str(sim.equity()),
        "win_rate_pct": attribution["win_rate_pct"],
        "win_rate_wilson_95pct": _win_rate_interval(wins, n),
        "profit_factor_excluding_open_position": attribution["profit_factor"],
        "max_closed_cash_drawdown_usd": attribution["max_closed_equity_drawdown_usd"],
        "by_side": sides,
        "warnings": [
            "These are ACTUALLY RECORDED LOCAL PAPER fills, not Coinbase fills or proof of live execution.",
            "Modeled fees and slippage only: funding cash postings, maintenance margin, liquidation, spread and market impact remain unmodeled.",
            "Wilson 95% win-rate interval assumes independent identically distributed trades; markets violate this assumption and win rate alone does not measure expectancy.",
            "An open paper position's unrealized mark is not a completed realized trade or guaranteed executable equity.",
            "Zero trades means INSUFFICIENT EVIDENCE, never zero risk or positive expectancy.",
            "No trade authority is provided by any possible audit result."
        ]
    }
