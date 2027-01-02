"""Deterministic, OFFLINE bridge from observed shadow decisions to SQLite paper ledger.

No Coinbase SDK, network requests or real trades. The same completed candles
and observed signals can be replayed after restart without duplicate fills.
Never synthesize signals during downtime or backdate observation timestamps.
"""
from __future__ import annotations

from decimal import Decimal

from crypto_market import BAR_SECONDS
from crypto_risk import size_contracts
from historical_backtest import decode
from paper_simulator import PaperOrder
from persistent_paper import PaperLedger
from shadow_paper_replay import observed_signals
from venue_calendar import confirms_entire_missing_span


def update_paper_ledger(history: dict, journal: dict, ledger: PaperLedger) -> dict:
    """Replay available contiguous 15m history into a durable paper ledger.

    Signals may only be considered at a bar OPEN occurring no earlier than
    their actual observation timestamp. Intent and fills are separate SQLite
    transactions, each restart-idempotent. If a historical candle is missing
    after the durable watermark the function fails closed.
    """
    bars = decode(history)["15m"]
    signals, legacy = observed_signals(journal)
    if not bars:
        raise ValueError("No closed 15-minute candles")
    step = BAR_SECONDS["15m"]
    state = ledger.snapshot()
    watermark = state["last_bar_start"]
    if watermark is not None:
        if bars[-1].start < watermark:
            # A stale history file cannot establish the account's current mark.
            raise ValueError("Paper history is older than durable ledger watermark")
        newer = [b for b in bars if b.start > watermark]
        if newer and newer[0].start != watermark + step and not confirms_entire_missing_span(watermark,newer[0].start):
            raise ValueError("Paper candle catch-up gap; cannot resume safely")
    else:
        newer = bars
    # Only the unprocessed candle segment needs contiguous OHLC. Older
    # irrelevant gaps must not permanently block a safely persisted account.
    # Preflight the FULL unprocessed slice before making any ledger writes.
    for previous, current in zip(newer, newer[1:]):
        if current.start != previous.start + step and not confirms_entire_missing_span(previous.start,current.start):
            raise ValueError("Historical 15-minute candle gap; paper state unchanged")

    statistics = {
        "legacy_without_observation_time": legacy,
        "flat": 0, "not_yet_observed": 0,
        "late": 0, "missing_setup": 0,
        "busy": 0, "too_small": 0, "queued": 0,
        "duplicate": 0, "historical_observation_already_passed": 0
    }
    cursor = 0
    # No retrospective journal entries may be introduced after this
    # ledger's watermark; only genuinely newly observed signals qualify.
    while cursor < len(signals) and watermark is not None and signals[cursor]["observed_ts"] <= watermark:
        statistics["historical_observation_already_passed"] += 1
        cursor += 1

    fills = []
    processed = 0
    verified_nontradable_skipped = 0
    for candle in newer:
        previous_processed=ledger.snapshot()["last_bar_start"]
        # A closed-session bridge is one atomic SQLite transaction that also
        # processes the FIRST REAL reopened candle, so it never commits a
        # synthetic paper candle watermark even if the process crashes.
        bridged=None
        if previous_processed is not None and candle.start>previous_processed+step:
            bridged=ledger.advance_over_confirmed_venue_closure(candle)
            verified_nontradable_skipped+=bridged["confirmed_nontradable_candles_skipped"]
        # At the bar open, only signals already OBSERVED are eligible.
        # Older journal entries not previously processed are never backfilled.
        while cursor < len(signals) and signals[cursor]["observed_ts"] <= candle.start:
            signal = signals[cursor]
            cursor += 1
            action = signal.get("action")
            close = int(signal["bar_close_unix"])
            observed = signal["observed_ts"]
            if action == "FLAT":
                statistics["flat"] += 1
                continue
            if action not in ("WATCH_LONG", "WATCH_SHORT"):
                raise ValueError("Unknown shadow signal action")
            if observed >= close + step or candle.start > close + 2 * step:
                statistics["late"] += 1
                continue
            setup = signal.get("hypothetical_setup") or {}
            if not all(k in setup for k in ("reference_price", "hypothetical_stop", "hypothetical_target")):
                statistics["missing_setup"] += 1
                continue
            snap = ledger.snapshot()
            if snap["simulator"]["pending"] or snap["simulator"]["has_position"]:
                statistics["busy"] += 1
                continue
            sized = size_contracts(equity=snap["simulator"]["equity_usd"],
                                   entry=setup["reference_price"],
                                   stop=setup["hypothetical_stop"])
            if not sized["can_size"]:
                statistics["too_small"] += 1
                continue
            order = PaperOrder(
                "LONG" if action == "WATCH_LONG" else "SHORT",
                sized["contracts"],
                Decimal(str(setup["hypothetical_stop"])),
                Decimal(str(setup["hypothetical_target"]))
            )
            outcome = ledger.enqueue_observed(
                order,
                signal_close=close, observed_ts=observed,
                signal_id=f"{signal.get('model', 'unknown')}:{close}"
            )
            statistics["queued" if outcome["status"] == "QUEUED" else "duplicate"] += 1
        outcome = bridged if bridged is not None else ledger.advance(candle, seconds=step)
        if outcome["status"] == "PROCESSED":
            processed += 1
            fills.extend(outcome["events"])

    statistics["not_yet_observed"] = len(signals) - cursor
    return {
        "mode": "OFFLINE_DURABLE_PAPER_REPLAY",
        "historical_candles_processed_this_run": processed,
        "confirmed_nontradable_15m_candles_skipped": verified_nontradable_skipped,
        "observed_signal_handling": statistics,
        "ledger": ledger.snapshot(),
        "new_fill_events": fills,
        "warning": "Simulated fills from closed OHLC candles only; no live exchange orders, funding, liquidation, or reliable live quote execution."
    }
