"""Point-in-time BTC research backtest. No Coinbase SDK or order methods.

Decision at a 15m bar CLOSE; paper fill no earlier than NEXT 15m bar OPEN.
Higher-timeframe indicators use bars that had closed by the decision time.
This is exploratory research, NOT profitability evidence or a live strategy.
"""
from __future__ import annotations

from bisect import bisect_right
from datetime import datetime, timezone
from decimal import Decimal

from crypto_market import Bar, BAR_SECONDS, metrics, normalize_bars, quality, latest_contiguous_bars
from crypto_risk import size_contracts
from paper_simulator import PaperOrder, PaperSimulator
from research_signals import evaluate
from paper_analytics import summarize_journal


def decode(payload: dict) -> dict[str, list[Bar]]:
    frames = {}
    as_of = int(datetime.fromisoformat(payload["as_of_utc"]).timestamp())
    for tf, records in payload["timeframes"].items():
        if tf not in BAR_SECONDS:
            raise ValueError("Unknown candle timeframe")
        frames[tf] = normalize_bars({"candles": records}, BAR_SECONDS[tf], now=as_of)
    for tf in BAR_SECONDS:
        if tf not in frames:
            raise ValueError("Missing required timeframe")
    return frames


def asof_market(frames: dict[str, list[Bar]], timestamp: int, *, history_bars: int = 75) -> dict:
    if history_bars < 51:
        raise ValueError("At least 51 indicator bars required")
    timeframes = {}
    for tf, full in frames.items():
        step = BAR_SECONDS[tf]
        # Candle END <= decision timestamp; never use an incomplete future bar.
        ends = [bar.start + step for bar in full]
        eligible = full[:bisect_right(ends, timestamp)]
        contiguous = latest_contiguous_bars(eligible, step)
        subset = contiguous[-history_bars:]
        q = quality(subset, step, now=timestamp, min_count=51)
        m = metrics(subset)
        timeframes[tf] = {"quality": q, "metrics": m}
    ready = all(v["quality"].get("ok") and v["metrics"]["status"] == "OK"
                for v in timeframes.values())
    return {"mode": "READ_ONLY_RESEARCH", "data_usable_for_research": ready,
            "timeframes": timeframes}


def run_backtest(payload: dict, *, starting_equity: str = "10000",
                 fee_rate: str = "0.001", slippage_bps: str = "5",
                 cooldown_bars: int = 4,
                 research_evaluator=None) -> dict:
    """Offline research; fail if the 15m execution interval contains a gap."""
    strategy = evaluate if research_evaluator is None else research_evaluator
    if not callable(strategy):
        raise ValueError("Research evaluator must be callable")
    if not 0 <= cooldown_bars <= 96:
        raise ValueError("Invalid cooldown")
    frames = decode(payload)
    bars = frames["15m"]
    if len(bars) < 5:
        raise ValueError("Insufficient execution candles")
    research_days = int(payload["research_days"])
    as_of = int(datetime.fromisoformat(payload["as_of_utc"]).timestamp())
    first_time = as_of - research_days * 86400
    execution = [bar for bar in bars if first_time <= bar.start < as_of]
    if len(execution) < 5:
        raise ValueError("No execution history")
    for a, b in zip(execution, execution[1:]):
        if b.start - a.start != BAR_SECONDS["15m"]:
            raise ValueError("Missing 15m candle in backtest execution window")

    sim = PaperSimulator(starting_equity=starting_equity, fee_rate=fee_rate,
                         slippage_bps=slippage_bps)
    decisions = {"FLAT": 0, "WATCH_LONG": 0, "WATCH_SHORT": 0}
    research_models = set()
    journal = []
    equity_curve = []
    last_exit_index = -cooldown_bars - 1
    for i, bar in enumerate(execution):
        # First process orders already queued after the preceding candle.
        for event in sim.advance(bar, seconds=BAR_SECONDS["15m"]):
            journal.append(event)
            if event["type"] == "EXIT":
                last_exit_index = i

        # Mark the same persistent paper account after EVERY completed bar.
        # No forced end-of-day exits, no resets, and no future candle prices.
        timestamp = bar.start + BAR_SECONDS["15m"]
        equity_curve.append({"timestamp": timestamp, "cash_usd": str(sim.cash),
                             "equity_usd": str(sim.equity()),
                             "has_position": sim.position is not None})
        # This decision is made *only after this bar closes*.
        market = asof_market(frames, timestamp)
        decision = strategy(market)
        if decision.get("trade_authorized") is not False:
            raise ValueError("Historical research evaluator unexpectedly permits live trades")
        action = decision.get("action")
        if action not in decisions:
            raise ValueError("Unexpected historical research action")
        research_models.add(decision["model"])
        decisions[action] += 1
        if i >= len(execution) - 1 or sim.pending is not None or sim.position is not None:
            continue
        if i - last_exit_index <= cooldown_bars or action not in ("WATCH_LONG", "WATCH_SHORT"):
            continue
        side = "LONG" if action == "WATCH_LONG" else "SHORT"
        sizing = size_contracts(equity=str(sim.equity()), entry=decision["reference_price"],
                                stop=decision["hypothetical_stop"])
        if not sizing["can_size"]:
            continue
        # A paper proposal can only be filled on the next bar, never immediately.
        sim.enqueue(PaperOrder(side, sizing["contracts"],
                               Decimal(decision["hypothetical_stop"]),
                               Decimal(decision["hypothetical_target"])))
        journal.append({"type": "SIGNAL", "time": timestamp, "side": side,
                        "contracts": sizing["contracts"], "decision_model": decision["model"]})

    attribution = summarize_journal(journal, starting_equity)
    if Decimal(attribution["realized_cash_change_usd"]) != Decimal(sim.summary()["realized_pnl_usd"]):
        raise ValueError("Paper journal attribution does not reconcile to simulated cash")

    return {"mode": "OFFLINE_PAPER_BACKTEST", "product_id": payload["product_id"],
            "research_days": research_days, "bars_processed": len(execution),
        "research_model_ids": sorted(research_models), "trade_authorized": False,
            "decisions": decisions, "simulator": sim.summary(),
            "performance": {key: value for key, value in attribution.items() if key != "trades"},
            "trades": attribution["trades"], "journal": journal,
            "equity_curve": equity_curve,
            "limitations": ["Same historical data used for research and simulation; not out-of-sample",
                            "No funding, maintenance margin, liquidation or order book impact",
                            "Fee/slippage assumptions are illustrative, not verified exchange cost data",
                            "No claim of profitable strategy or order-execution authority"]}
