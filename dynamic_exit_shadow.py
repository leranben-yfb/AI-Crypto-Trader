"""Standalone BTC dynamic exit research; NEVER edits the active paper ledger.

OHLC safety:
- A modeled stop/target is evaluated using levels that existed BEFORE this bar.
- A tightened stop is computed only after this bar CLOSES and is eligible for
  the NEXT bar, never retroactively within the same candle.
- Stops may tighten but NEVER widen. A trend reversal raises a warning, not
  an untested automatic close.
- Missing/duplicate bars fail closed; no fabricated OHLC/orderbook liquidity.
- This module has no exchange API, paper SQLite or order submission methods.

All policy parameters are RESEARCH HYPOTHESES and are not an estimated edge.
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

from crypto_market import Bar


def dec(value) -> Decimal:
    try:
        result=Decimal(str(value))
    except (TypeError,ValueError,InvalidOperation) as exc:
        raise ValueError("Malformed adaptive risk decimal") from exc
    if not result.is_finite():
        raise ValueError("Non-finite adaptive risk decimal")
    return result


@dataclass(frozen=True)
class DynamicExitPolicy:
    breakeven_after_r: Decimal = Decimal("1")
    atr_trail_after_r: Decimal = Decimal("1.5")
    atr_trail_multiplier: Decimal = Decimal("2")

    def __post_init__(self):
        if not (dec(self.breakeven_after_r)>0 and
                dec(self.atr_trail_after_r)>=dec(self.breakeven_after_r) and
                dec(self.atr_trail_multiplier)>0):
            raise ValueError("Invalid research-only stop management policy")


class DynamicExitShadow:
    """Independent hypothetical lifecycle with a next-bar-effective stop.

    Call on_bar for only genuinely observed, contiguous COMPLETED 15m candles.
    Entry is an existing simulated fill, not a newly inferred trade.
    """

    def __init__(self, *, side: str, entry: str, stop: str, target: str,
                 contracts: int, entry_bar_start: int,
                 contract_btc: str = "0.01", fee_rate: str = "0.001",
                 slippage_bps: str = "5", policy: DynamicExitPolicy | None = None):
        self.policy=policy or DynamicExitPolicy()
        if side not in ("LONG","SHORT") or type(contracts) is not int or contracts<1:
            raise ValueError("Invalid shadow position direction or size")
        if type(entry_bar_start) is not int or entry_bar_start % 900:
            raise ValueError("Invalid shadow entry 15m timestamp")
        self.side=side
        self.entry=dec(entry)
        self.initial_stop=dec(stop)
        self.stop=self.initial_stop
        self.target=dec(target)
        self.unit=dec(contract_btc)
        self.fee=dec(fee_rate)
        self.slippage=dec(slippage_bps)/Decimal(10000)
        self.contracts=contracts
        self.next_bar_start=entry_bar_start
        self.risk_per_btc=abs(self.entry-self.stop)
        self.best_favorable_price=self.entry
        self.closed=False
        self.exit=None
        if not (self.entry>0 and self.stop>0 and self.target>0 and self.unit>0
                and self.risk_per_btc>0 and Decimal(0)<=self.fee<=Decimal(".05")
                and Decimal(0)<=self.slippage<=Decimal(".05")):
            raise ValueError("Invalid initial shadow protection")
        if side=="LONG" and not self.stop<self.entry<self.target:
            raise ValueError("Invalid long protective geometry")
        if side=="SHORT" and not self.target<self.entry<self.stop:
            raise ValueError("Invalid short protective geometry")

    def on_bar(self, bar: Bar, *, atr: str | None, trend15: str | None = None,
               trend1h: str | None = None) -> dict:
        if self.closed:
            raise ValueError("Cannot evaluate candle after shadow exit")
        if bar.start != self.next_bar_start:
            raise ValueError("Missing, repeated or out-of-order 15m candle")
        if any(not dec(x)>0 for x in (bar.open,bar.high,bar.low,bar.close)):
            raise ValueError("Invalid bar price")
        if bar.high<max(bar.open,bar.low,bar.close) or bar.low>min(bar.open,bar.high,bar.close):
            raise ValueError("Inconsistent OHLC")
        if trend15 not in ("BULL","BEAR","MIXED",None) or trend1h not in ("BULL","BEAR","MIXED",None):
            raise ValueError("Unknown trend classification")
        if atr is not None and dec(atr)<=0:
            raise ValueError("Invalid ATR")
        old_stop=self.stop
        self.next_bar_start += 900
        long=self.side=="LONG"
        touched_stop=bar.low<=old_stop if long else bar.high>=old_stop
        touched_target=bar.high>=self.target if long else bar.low<=self.target
        # This is the bar's previously set stop; no look-ahead trailing.
        if touched_stop or touched_target:
            reason="STOP" if touched_stop else "TARGET"
            fill_base=(min(bar.open,old_stop) if long else max(bar.open,old_stop)) if touched_stop else self.target
            fill=fill_base*(Decimal(1)+self.slippage if (self.side=="SHORT") else Decimal(1)-self.slippage)
            gross=(fill-self.entry)*self.unit*self.contracts*(1 if long else -1)
            exit_fee=fill*self.unit*self.contracts*self.fee
            entry_fee=self.entry*self.unit*self.contracts*self.fee
            self.closed=True
            self.exit={
                "reason":reason, "candle_start":bar.start,
                "fill_price":str(fill), "gross_pnl_usd":str(gross),
                "closed_net_pnl_after_both_fees_usd":str(gross-entry_fee-exit_fee)}
            return {"mode":"SHADOW_DYNAMIC_RISK_ONLY","trade_authorized":False,
                    "status":"SHADOW_EXIT_MODELED","old_stop":str(old_stop),
                    "new_stop":str(old_stop),"effective_from_bar_start":None,
                    "exit":self.exit,"reasons":["Pre-existing protective level hit on completed OHLC"]}
        favorable=bar.high if long else bar.low
        self.best_favorable_price=max(self.best_favorable_price,favorable) if long else min(self.best_favorable_price,favorable)
        favorable_r=((self.best_favorable_price-self.entry) if long else
                     (self.entry-self.best_favorable_price))/self.risk_per_btc
        candidates=[self.stop]
        reasons=[]
        if favorable_r>=self.policy.breakeven_after_r:
            # This is price break-even; fees may still make a net LOSS.
            candidates.append(self.entry)
            reasons.append("PRICE_BREAKEVEN_RESEARCH_THRESHOLD")
        if favorable_r>=self.policy.atr_trail_after_r and atr is not None:
            candidate=(bar.close-self.policy.atr_trail_multiplier*dec(atr) if long
                       else bar.close+self.policy.atr_trail_multiplier*dec(atr))
            # A newly calculated stop cannot be guaranteed inside current price.
            # If it has crossed the observed close, refuse adjustment, not an
            # invented current-bar or favorable next-bar fill.
            if (candidate<bar.close if long else candidate>bar.close) and candidate>0:
                candidates.append(candidate)
                reasons.append("AFTER_CLOSE_ATR_TRAIL_RESEARCH")
        desired=max(candidates) if long else min(candidates)
        self.stop=desired
        opposite="BEAR" if long else "BULL"
        flags=[]
        if trend15==opposite:
            flags.append("15M_OPPOSES_POSITION")
        if trend1h==opposite:
            flags.append("1H_OPPOSES_POSITION")
        if trend15 is None or trend1h is None:
            flags.append("TREND_DIAGNOSTICS_INCOMPLETE")
        return {
            "mode":"SHADOW_DYNAMIC_RISK_ONLY",
            "trade_authorized":False,"status":"SHADOW_POSITION_OPEN",
            "side":self.side,"old_stop":str(old_stop),
            "new_stop":str(self.stop),
            "stop_tightened":self.stop!=old_stop,
            "effective_from_bar_start":self.next_bar_start,
            "best_favorable_r":str(favorable_r),
            "risk_warnings":flags,
            "reasons":reasons,
            "notice":"Next-bar shadow stop only; never modifies original fixed-stop paper position."}

    def snapshot(self) -> dict:
        return {"mode":"SHADOW_DYNAMIC_RISK_ONLY","trade_authorized":False,
                "status":"CLOSED" if self.closed else "OPEN",
                "side":self.side,"contracts":self.contracts,
                "entry":str(self.entry),"initial_stop":str(self.initial_stop),
                "current_shadow_stop":str(self.stop),"original_target":str(self.target),
                "next_expected_candle_start":self.next_bar_start,
                "exit":self.exit}
