"""Read-only, fill-level BTC hypothetical trade review with entry/exit geometry.

Reads ACTUAL locally saved SQLite paper INTENT/ENTRY/EXIT events, never
reconstructs missing fills or contacts Coinbase. This is bar-based modeled
execution: ENTRY/EXIT timestamps identify 15m candle STARTS, not exact
intrabar exchange executions. Exposure ratio is not actual venue leverage,
margin deposited, or liquidation exposure.
"""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

from forward_paper_audit import _read_only_uri, audit_forward_paper
from paper_analytics import summarize_journal
from persistent_paper import _load


def _utc(stamp: int) -> str:
    if type(stamp) is not int or stamp < 0 or stamp % 900:
        raise ValueError("Invalid candle-start timestamp in paper trade")
    return datetime.fromtimestamp(stamp, timezone.utc).isoformat()


def _pct(numerator: Decimal, denominator: Decimal) -> str:
    if denominator <= 0:
        raise ValueError("Cannot compute research ratio with zero denominator")
    return str(numerator * Decimal("100") / denominator)


def review_forward_trades(ledger_path: Path) -> dict:
    """Describe the durable paper ledger; all times are bar starts."""
    checkpoint = audit_forward_paper(ledger_path)
    if checkpoint["status"] == "NO_LEDGER":
        return {
            "mode": "LOCAL_PAPER_TRADE_REVIEW_ONLY",
            "trade_authorized": False,
            "status": "NO_LEDGER",
            "completed_trades": 0,
            "trades": [],
            "notice": "No local paper ledger; no hypothetical fills inferred.",
        }
    path = Path(ledger_path)
    db = sqlite3.connect(_read_only_uri(path), uri=True, timeout=5)
    try:
        db.execute("BEGIN")
        row = db.execute("SELECT state FROM account WHERE id=1").fetchone()
        if row is None:
            raise ValueError("Missing durable paper state")
        sim, _ = _load(row[0])
        events = db.execute(
            "SELECT kind,bar_start,payload FROM events ORDER BY id").fetchall()
        db.execute("COMMIT")
    finally:
        db.close()

    cash = sim.starting_equity
    pending = None
    opened = None
    completed = []
    fills = []
    for kind, start, raw in events:
        item = json.loads(raw)
        if not isinstance(item, dict):
            raise ValueError("Invalid saved paper event")
        if kind == "INTENT":
            if pending is not None or opened is not None:
                raise ValueError("Overlapping saved paper intent")
            if item.get("side") not in ("LONG", "SHORT") or type(item.get("contracts")) is not int or item["contracts"] <= 0:
                raise ValueError("Invalid saved paper intent")
            pending = item
        elif kind == "SKIPPED":
            if pending is None or opened is not None:
                raise ValueError("Unpaired paper skip")
            fills.append(item)
            pending = None
        elif kind == "ENTRY":
            fills.append(item)
            if pending is None or opened is not None:
                raise ValueError("Saved paper entry lacks intent")
            if item.get("side") != pending["side"] or item.get("contracts") != pending["contracts"]:
                raise ValueError("Saved paper entry mismatches intent")
            if _utc(start) != _utc(item["time"]):
                raise ValueError("Misaligned modeled paper entry")
            entry = Decimal(item["price"])
            stop = Decimal(pending["stop"])
            target = Decimal(pending["target"])
            fee = Decimal(item["fee"])
            qty = item["contracts"]
            if not all(x.is_finite() and x > 0 for x in (entry, stop, target)):
                raise ValueError("Malformed paper trade price")
            if not ((stop < entry < target) if item["side"] == "LONG" else (target < entry < stop)):
                raise ValueError("Invalid paper stop/target arrangement")
            notional = entry * sim.unit * qty
            if not fee.is_finite() or fee < 0 or fee != notional * sim.fee:
                raise ValueError("Entry commission disagrees with persisted paper fee rate")
            if cash <= fee:
                raise ValueError("Paper entry fee exceeds prior simulated cash")
            opened = {
                "intent": pending, "entry": item,
                "entry_time": start, "entry_price": entry,
                "stop": stop, "target": target,
                "entry_fee": fee, "entry_notional": notional,
                "initial_cash": cash,
            }
            cash -= fee
            pending = None
        elif kind == "EXIT":
            fills.append(item)
            if opened is None:
                raise ValueError("Paper exit lacks saved entry")
            if item.get("side") != opened["entry"]["side"] or item.get("contracts") != opened["entry"]["contracts"]:
                raise ValueError("Paper exit mismatches entry")
            if _utc(start) != _utc(item["time"]) or start < opened["entry_time"]:
                raise ValueError("Invalid simulated exit timestamp")
            if item.get("reason") not in ("STOP", "TARGET"):
                raise ValueError("Unexpected modeled exit reason")
            price = Decimal(item["price"])
            gross = Decimal(item["gross_pnl"])
            exit_fee = Decimal(item["exit_fee"])
            net_exit = Decimal(item["exit_net_pnl"])
            if not all(x.is_finite() for x in (price, gross, exit_fee, net_exit)) or price <= 0 or exit_fee < 0:
                raise ValueError("Invalid exit price or P&L")
            quantity = opened["entry"]["contracts"]
            side = opened["entry"]["side"]
            expected_gross = (price - opened["entry_price"]) * sim.unit * quantity * (1 if side == "LONG" else -1)
            if gross != expected_gross or exit_fee != price * sim.unit * quantity * sim.fee or net_exit != gross - exit_fee:
                raise ValueError("Paper exit price, quantity, fees or P&L does not reconcile")
            cash += net_exit
            if "cash" in item and abs(cash - Decimal(item["cash"])) > Decimal("0.00000001"):
                raise ValueError("Paper trade recorded cash mismatch")
            entry_net = net_exit - opened["entry_fee"]
            direction = Decimal("1") if side == "LONG" else Decimal("-1")
            favorable_move = direction * (price - opened["entry_price"])
            completed.append({
                "mode": "CLOSED_SIMULATED_PAPER_TRADE",
                "side": side,
                "signal_id": opened["intent"].get("id"),
                "signal_candle_close_utc": _utc(int(opened["intent"]["signal_close"])),
                "first_eligible_candle_start_utc": _utc(int(opened["intent"]["eligible_bar_start"])),
                "entry_candle_start_utc": _utc(opened["entry_time"]),
                "exit_candle_start_utc": _utc(start),
                "holding_candle_start_difference_minutes": (start-opened["entry_time"])//60,
                "contracts": quantity,
                "contract_btc": str(sim.unit),
                "btc_equivalent": str(sim.unit * quantity),
                "entry_simulated_fill_usd_per_btc": str(opened["entry_price"]),
                "exit_simulated_fill_usd_per_btc": str(price),
                "hypothetical_stop_usd_per_btc": str(opened["stop"]),
                "hypothetical_target_usd_per_btc": str(opened["target"]),
                "exit_reason": item["reason"],
                "initial_paper_notional_usd": str(opened["entry_notional"]),
                "effective_account_notional_ratio_x": str(opened["entry_notional"] / opened["initial_cash"]),
                "favorable_underlying_price_change_pct": _pct(favorable_move, opened["entry_price"]),
                "entry_fee_usd": str(opened["entry_fee"]),
                "exit_fee_usd": str(exit_fee),
                "gross_pnl_usd": str(gross),
                "closed_net_pnl_usd": str(entry_net),
                "net_return_on_initial_paper_notional_pct": _pct(entry_net, opened["entry_notional"]),
                "net_return_on_pre_entry_paper_cash_pct": _pct(entry_net, opened["initial_cash"]),
                "stop_distance_from_fill_usd_per_btc": str(abs(opened["stop"]-opened["entry_price"])),
                "target_distance_from_fill_usd_per_btc": str(abs(opened["target"]-opened["entry_price"])),
                "planned_reward_to_stop_distance_at_fill": str(
                    abs(opened["target"]-opened["entry_price"]) /
                    abs(opened["stop"]-opened["entry_price"])),
            })
            opened = None
        elif kind == "VENUE_CLOSED":
            if pending is not None or opened is not None:
                raise ValueError("Open paper exposure during confirmed venue closure")
        else:
            raise ValueError("Unexpected paper lifecycle event kind")

    attribution = summarize_journal(fills, str(sim.starting_equity))
    if attribution["closed_trades"] != len(completed) or len(completed) != checkpoint["closed_trades"]:
        raise ValueError("Independent paper closed-trade counts disagree")
    if Decimal(attribution["closed_trade_net_pnl_usd"]) != sum(
            (Decimal(x["closed_net_pnl_usd"]) for x in completed), Decimal(0)):
        raise ValueError("Independent paper completed P&L disagrees")
    if cash != sim.cash or str(sim.cash) != checkpoint["hypothetical_cash_usd"]:
        raise ValueError("Paper review account cash changed during inspection or does not reconcile")
    if (opened is not None) != checkpoint["open_paper_position"] or (pending is not None) != checkpoint["pending_paper_entry"]:
        raise ValueError("Paper review open and pending status disagree")
    return {
        "mode": "LOCAL_PAPER_TRADE_REVIEW_ONLY",
        "status": "NO_COMPLETED_PAPER_TRADES" if not completed else "CLOSED_HYPOTHETICAL_TRADES_REVIEWED",
        "trade_authorized": False,
        "completed_trades": len(completed),
        "total_simulated_closed_net_pnl_usd": checkpoint["closed_trade_net_pnl_usd"],
        "has_open_simulated_position": opened is not None,
        "pending_simulated_entry": pending is not None,
        "trades": completed,
        "critical_limits": [
            "Trades are local hypothetical fills, not Coinbase orders, executions, settlements or broker statements.",
            "Entry and exit timestamps are FIRST TIMES of their 15-minute OHLC candles, not proven exact intrabar execution times.",
            "The holding duration is candle-start separation; intrabar target and stop hit times are unknown.",
            "Effective notional/account ratio is NOT actual exchange leverage, deposited margin, or liquidation risk.",
            "Modeled entry/exit fees and slippage are simplified; funding cash, maintenance margin and real slippage are not included.",
            "The system cannot determine what fraction of the full underlying BTC move was captured without an independently defined market swing and contemporaneous tradable quotes.",
            "Review results do not demonstrate a positive trading edge or authorize real orders.",
        ],
    }
