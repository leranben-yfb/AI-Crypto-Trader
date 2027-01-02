"""Offline replay of ONLY genuinely observed Coinbase shadow signals.

No Coinbase SDK, network calls, order placement, or broker-side state. Replay
uses existing completed BTC futures OHLCV. It never fills before the moment
a candidate was actually observed; bars opening before observation are ineligible.
"""
from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

from crypto_market import BAR_SECONDS, latest_contiguous_bars
from crypto_risk import size_contracts
from historical_backtest import decode
from paper_analytics import summarize_journal
from paper_simulator import PaperOrder, PaperSimulator


def _unix(iso: str) -> int:
    date = datetime.fromisoformat(str(iso).replace("Z", "+00:00"))
    if date.tzinfo is None or date.utcoffset().total_seconds() != 0:
        raise ValueError("Shadow timestamps must be explicit UTC")
    return int(date.timestamp())


def observed_signals(journal: dict) -> tuple[list[dict], int]:
    if journal.get("schema") != 1 or not isinstance(journal.get("entries"), list):
        raise ValueError("Invalid shadow journal schema")
    events, legacy_skipped = [], 0
    previous = None
    for item in journal["entries"]:
        close = int(item["bar_close_unix"])
        if close % 900 or (previous is not None and close <= previous):
            raise ValueError("Out-of-order or unaligned shadow journal")
        previous = close
        if item.get("research_only") is not True:
            raise ValueError("Untrusted signal authority")
        if "observed_utc" not in item:
            # Old journal entries cannot prove when the app actually saw
            # the signal, so they must not produce retroactive paper trades.
            legacy_skipped += 1
            continue
        seen = _unix(item["observed_utc"])
        if seen < close:
            raise ValueError("Signal observation precedes candle close")
        events.append({**item, "observed_ts": seen})
    return events, legacy_skipped


def replay_observed_signals(history: dict, journal: dict, *, starting_equity: str = "10000",
                            fee_rate: str = "0.001", slippage_bps: str = "5") -> dict:
    source_bars = decode(history)["15m"]
    # Do not bridge exchange-data gaps or invent OHLC prices.
    frame = latest_contiguous_bars(source_bars, BAR_SECONDS["15m"])
    if not frame:
        raise ValueError("No continuous 15-minute bars available")
    signals, legacy = observed_signals(journal)
    sim = PaperSimulator(starting_equity=starting_equity, fee_rate=fee_rate,
                         slippage_bps=slippage_bps)
    events = []
    signal_index = 0
    processed = 0
    skipped = {"legacy_missing_observation_time": legacy, "flat": 0,
               "missing_setup": 0, "late_observation": 0, "position_busy": 0,
               "cannot_size": 0}
    for candle in frame:
        # At a candle open, only information actually seen by then can trigger
        # a paper order. Otherwise we would invent a fill before observation.
        while signal_index < len(signals) and signals[signal_index]["observed_ts"] <= candle.start:
            candidate = signals[signal_index]
            signal_index += 1
            action = candidate["action"]
            close = int(candidate["bar_close_unix"])
            if action == "FLAT":
                skipped["flat"] += 1
                continue
            if action not in ("WATCH_LONG", "WATCH_SHORT"):
                raise ValueError("Unknown shadow action")
            # Stop reuse of a very old signal after an outage. Require an
            # observed alert within its original completed-bar period.
            if candidate["observed_ts"] >= close + 900 or candle.start > close + 1800:
                skipped["late_observation"] += 1
                continue
            if sim.pending is not None or sim.position is not None:
                skipped["position_busy"] += 1
                continue
            setup = candidate.get("hypothetical_setup") or {}
            if not all(k in setup for k in ("reference_price", "hypothetical_stop", "hypothetical_target")):
                skipped["missing_setup"] += 1
                continue
            sized = size_contracts(equity=str(sim.equity()), entry=setup["reference_price"],
                                   stop=setup["hypothetical_stop"])
            if not sized["can_size"]:
                skipped["cannot_size"] += 1
                continue
            sim.enqueue(PaperOrder("LONG" if action == "WATCH_LONG" else "SHORT",
                                   sized["contracts"], Decimal(setup["hypothetical_stop"]),
                                   Decimal(setup["hypothetical_target"])))
            events.append({"type": "OBSERVED_SIGNAL", "time": candidate["observed_ts"],
                           "eligible_bar_start": candle.start, "side": action,
                           "contracts": sized["contracts"]})
        events.extend(sim.advance(candle))
        processed += 1
    # No fill for signals observed after last completed historical bar;
    # a future bar must be collected before any paper trade can be claimed.
    awaiting = len(signals) - signal_index
    accounting_events = [event for event in events if event["type"] in
                         ("SIGNAL", "SKIPPED", "ENTRY", "EXIT")]
    attribution = summarize_journal(accounting_events, starting_equity)
    if Decimal(attribution["realized_cash_change_usd"]) != Decimal(sim.summary()["realized_pnl_usd"]):
        raise ValueError("Paper replay journal does not reconcile to cash")
    return {"mode": "OBSERVED_SHADOW_OFFLINE_PAPER",
            "historical_bars_processed": processed,
            "observed_signals_with_timestamps": len(signals),
            "awaiting_future_bars": awaiting, "skipped": skipped,
            "simulator": sim.summary(), "performance": {
                k: v for k, v in attribution.items() if k != "trades"},
            "trades": attribution["trades"], "events": events,
            "warnings": [
                "No exchange orders or account access; uses read-only historical market candles.",
                "No automatic paper position persistence; entire history/journal replayed from scratch.",
                "Paper fills start no earlier than bar open at/after actual signal observation.",
                "Estimated costs, no funding, real exchange margin or guaranteed protective fills."
            ]}
