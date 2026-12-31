"""Offline BTC futures paper-fill simulator. NO Coinbase SDK imports or live orders.

A signal generated after the close of bar N is eligible to fill only at the
OPEN of bar N+1. Bars are provided in increasing time order and must be complete.
When both stop and target touch within one bar, the simulator assumes the STOP
was hit first (conservative OHLC ambiguity policy). No financing is modeled.
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Iterable
from crypto_market import Bar

D = lambda value: Decimal(str(value))


@dataclass(frozen=True)
class PaperOrder:
    side: str  # LONG or SHORT
    contracts: int
    stop: Decimal
    target: Decimal


@dataclass
class PaperPosition:
    side: str
    contracts: int
    entry_price: Decimal
    stop: Decimal
    target: Decimal
    entry_time: int


class PaperSimulator:
    def __init__(self, *, starting_equity: str = "10000", contract_btc: str = "0.01",
                 fee_rate: str = "0.001", slippage_bps: str = "5"):
        self.starting_equity = D(starting_equity)
        self.cash = D(starting_equity)
        self.unit = D(contract_btc)
        self.fee = D(fee_rate)
        self.slippage = D(slippage_bps) / D(10000)
        if self.cash <= 0 or self.unit <= 0 or not all(v.is_finite() for v in
                 (self.cash, self.unit, self.fee, self.slippage)) or not D(0) <= self.fee <= D("0.05") or not D(0) <= self.slippage <= D("0.05"):
            raise ValueError("Invalid simulator parameters")
        self.pending: PaperOrder | None = None
        self.position: PaperPosition | None = None
        self.trades: list[dict] = []
        self.last_bar_start: int | None = None
        self.last_close: Decimal | None = None

    def enqueue(self, order: PaperOrder):
        if self.pending is not None or self.position is not None:
            raise ValueError("A paper position or pending entry already exists")
        if order.side not in ("LONG", "SHORT") or not isinstance(order.contracts, int) or order.contracts <= 0:
            raise ValueError("Invalid direction or contract count")
        if not all(D(x).is_finite() and D(x) > 0 for x in (order.stop, order.target)):
            raise ValueError("Invalid protective prices")
        self.pending = order

    def _fill(self, base: Decimal, side: str, opening: bool) -> Decimal:
        buy = (side == "LONG") == opening
        return base * (D(1) + self.slippage if buy else D(1) - self.slippage)

    def advance(self, bar: Bar, *, seconds: int = 900) -> list[dict]:
        """Consume exactly one *closed* OHLC bar; no intrabar order decisions."""
        if seconds <= 0 or bar.start % seconds:
            raise ValueError("Misaligned bar")
        if self.last_bar_start is not None and bar.start != self.last_bar_start + seconds:
            # Never simulate across missing or repeated bars.
            raise ValueError("Paper simulation requires contiguous increasing bars")
        if min(bar.open, bar.high, bar.low, bar.close) <= 0 or bar.high < max(bar.open,bar.close,bar.low) or bar.low > min(bar.open,bar.close,bar.high):
            raise ValueError("Invalid OHLC data")
        self.last_bar_start = bar.start
        self.last_close = bar.close
        events = []
        if self.pending is not None and self.position is None:
            request = self.pending
            self.pending = None
            fill = self._fill(bar.open, request.side, True)
            valid = request.stop < fill < request.target if request.side == "LONG" else request.target < fill < request.stop
            if not valid:
                events.append({"type": "SKIPPED", "time": bar.start, "reason": "open invalidated proposed stop/target"})
            else:
                cost = fill * self.unit * request.contracts * self.fee
                if cost > self.cash:
                    events.append({"type": "SKIPPED", "time": bar.start, "reason": "entry fee exceeds cash"})
                else:
                    self.cash -= cost
                    self.position = PaperPosition(request.side, request.contracts, fill,
                                                  request.stop, request.target, bar.start)
                    events.append({"type": "ENTRY", "time": bar.start, "side": request.side,
                                   "contracts": request.contracts, "price": str(fill), "fee": str(cost)})
        if self.position is not None:
            p = self.position
            long = p.side == "LONG"
            stop_hit = bar.low <= p.stop if long else bar.high >= p.stop
            target_hit = bar.high >= p.target if long else bar.low <= p.target
            if stop_hit or target_hit:
                # Stop priority when ambiguous. Opening gap beyond stop fills at
                # the adverse open rather than the intended protective price.
                reason = "STOP" if stop_hit else "TARGET"
                base = (min(bar.open, p.stop) if long else max(bar.open, p.stop)) if stop_hit else p.target
                fill = self._fill(base, p.side, False)
                gross = (fill - p.entry_price) * self.unit * p.contracts * (1 if long else -1)
                fee = fill * self.unit * p.contracts * self.fee
                net = gross - fee
                self.cash += net
                record = {"type": "EXIT", "time": bar.start, "side": p.side, "reason": reason,
                          "contracts": p.contracts, "price": str(fill),
                          "gross_pnl": str(gross), "exit_fee": str(fee),
                          "exit_net_pnl": str(net), "cash": str(self.cash)}
                events.append(record)
                self.trades.append(record)
                self.position = None
        return events

    def equity(self) -> Decimal:
        if self.position is None or self.last_close is None:
            return self.cash
        p = self.position
        unrealized = (self.last_close - p.entry_price) * self.unit * p.contracts * (1 if p.side == "LONG" else -1)
        return self.cash + unrealized

    def summary(self) -> dict:
        return {"mode": "OFFLINE_PAPER_ONLY", "cash_usd": str(self.cash),
                "equity_usd": str(self.equity()), "closed_trades": len(self.trades),
                "realized_pnl_usd": str(self.cash - self.starting_equity),
                "pending": self.pending is not None, "has_position": self.position is not None,
                "warning": "Simplified estimates. No funding, liquidation, queue position, market impact, or guaranteed fills."}
