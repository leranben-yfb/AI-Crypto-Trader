"""Offline Coinbase Advanced Trade level2 book reconstruction RESEARCH ONLY.

Consumes injected, previously received WebSocket envelope dictionaries.
No sockets, subscriptions, keys, Coinbase SDK, positions or trade execution.
Sequence numbers are per CONNECTION across channels: call ingest for EVERY
sequenced envelope before filtering l2_data. Any gap invalidates the book
until an independent NEW connection with a fresh snapshot. A spot BTC-USD
book is never accepted for our distinct BTC futures contract.
"""
from __future__ import annotations
from decimal import Decimal, InvalidOperation
from datetime import datetime, timezone
from crypto_market import PRODUCT_ID


def _value(v, *, allow_zero=False) -> Decimal:
    try:
        d=Decimal(str(v))
    except (ValueError,TypeError,InvalidOperation) as exc:
        raise ValueError("Invalid level2 numeric data") from exc
    if not d.is_finite() or (d < 0 if allow_zero else d <= 0):
        raise ValueError("Invalid level2 numeric data")
    return d


def _time(t: str) -> datetime:
    if not isinstance(t,str):
        raise ValueError("Missing level2 timestamp")
    try:
        parsed=datetime.fromisoformat(t.replace("Z","+00:00"))
    except ValueError as exc:
        raise ValueError("Invalid level2 UTC event timestamp") from exc
    if parsed.tzinfo is None or parsed.utcoffset().total_seconds()!=0:
        raise ValueError("Invalid level2 UTC timezone")
    return parsed


class ShadowLevel2Book:
    """Experimental futures-only normalized book; NEVER a trade signal."""

    def __init__(self, product_id: str = PRODUCT_ID):
        if product_id != PRODUCT_ID:
            raise ValueError("Refusing non-futures or unexpected product order book")
        self.product_id=product_id
        self.connection_generation=0
        self.reset()

    def reset(self):
        self.connection_generation+=1
        self.last_sequence=None
        self.last_event_time=None
        self.synced=False
        self.invalid=False
        self.bids={}
        self.asks={}

    def _update(self, update, bids, asks):
        if not isinstance(update,dict) or update.get("side") not in ("bid","offer"):
            raise ValueError("Invalid level2 side")
        price=_value(update.get("price_level"))
        qty=_value(update.get("new_quantity"),allow_zero=True)
        stamp=_time(update.get("event_time"))
        levels=bids if update["side"]=="bid" else asks
        if qty==0:
            levels.pop(price,None)
        else:
            levels[price]=qty
        return stamp

    def ingest(self, envelope: dict) -> dict:
        if self.invalid:
            raise ValueError("Broken book must reset its connection before reuse")
        if not isinstance(envelope,dict):
            self.invalid=True
            raise ValueError("Invalid WebSocket envelope")
        seq=envelope.get("sequence_num")
        if type(seq) is not int or seq<0:
            self.invalid=True
            raise ValueError("Missing WebSocket connection sequence")
        if self.last_sequence is not None and seq!=self.last_sequence+1:
            self.invalid=True
            self.synced=False
            self.bids.clear()
            self.asks.clear()
            raise ValueError("Level2 connection sequence gap: reconnect and await fresh snapshot")
        self.last_sequence=seq
        if envelope.get("channel")!="l2_data":
            return {"status":"NON_BOOK_ENVELOPE","trade_authorized":False}
        if self.invalid:
            raise ValueError("Broken book must reset its connection before reuse")
        events=envelope.get("events")
        if not isinstance(events,list) or not events:
            self.invalid=True
            self.synced=False
            raise ValueError("Missing level2 events")
        try:
            for event in events:
                if not isinstance(event,dict) or event.get("type") not in ("snapshot","update"):
                    raise ValueError("Invalid level2 event type")
                if event.get("product_id")!=self.product_id:
                    raise ValueError("Unexpected level2 product; do not substitute BTC spot")
                if event["type"]=="update" and not self.synced:
                    raise ValueError("Level2 update before initial book snapshot")
                bids={} if event["type"]=="snapshot" else dict(self.bids)
                asks={} if event["type"]=="snapshot" else dict(self.asks)
                updates=event.get("updates")
                if not isinstance(updates,list):
                    raise ValueError("Missing level2 updates")
                latest=None
                for item in updates:
                    timestamp=self._update(item,bids,asks)
                    latest=max(latest,timestamp) if latest is not None else timestamp
                if not bids or not asks or max(bids)>=min(asks):
                    raise ValueError("Empty or crossed order book")
                self.bids=bids
                self.asks=asks
                self.synced=True
                if latest is not None:
                    if self.last_event_time is not None and latest<self.last_event_time:
                        raise ValueError("Regressing order book event timestamp")
                    self.last_event_time=latest
        except (ValueError,TypeError,KeyError):
            self.invalid=True
            self.synced=False
            self.bids.clear()
            self.asks.clear()
            raise
        return {"status":"BOOK_UPDATED","trade_authorized":False}

    def metrics(self, *, now: datetime, stale_seconds: int=10,
                max_levels: int=5) -> dict:
        base={"mode":"BTC_FUTURES_BOOK_SHADOW_ONLY","trade_authorized":False,
              "product_id":self.product_id,
              "connection_generation":self.connection_generation}
        if not isinstance(stale_seconds,int) or stale_seconds<=0 or not isinstance(max_levels,int) or max_levels<1:
            raise ValueError("Invalid level2 inspection limits")
        if not self.synced or self.invalid or self.last_event_time is None:
            return {**base,"status":"BOOK_UNVERIFIED_OR_UNSYNCED"}
        if now.tzinfo is None or now.utcoffset().total_seconds()!=0:
            raise ValueError("Level2 inspection requires UTC")
        age=(now-self.last_event_time).total_seconds()
        if age< -5 or age>stale_seconds:
            return {**base,"status":"BOOK_STALE_OR_CLOCK_INVALID"}
        bid=max(self.bids)
        ask=min(self.asks)
        if bid>=ask:
            raise ValueError("Crossed best prices")
        bid_qty=sum((self.bids[k] for k in sorted(self.bids,reverse=True)[:max_levels]),Decimal(0))
        ask_qty=sum((self.asks[k] for k in sorted(self.asks)[:max_levels]),Decimal(0))
        denominator=bid_qty+ask_qty
        if denominator<=0:
            return {**base,"status":"BOOK_INSUFFICIENT_DEPTH"}
        return {
            **base,"status":"BOOK_VERIFIED_RESEARCH_ONLY",
            "best_bid":str(bid),"best_ask":str(ask),
            "spread_bps":str((ask-bid)/((ask+bid)/2)*10000),
            "top_n_level_bid_quantity":str(bid_qty),
            "top_n_level_ask_quantity":str(ask_qty),
            "top_n_level_imbalance":str((bid_qty-ask_qty)/denominator),
            "age_seconds":age,"number_of_levels_per_side":max_levels,
            "warning":"Displayed resting liquidity can be spoofed, cancelled or crossed; no edge or trade authorization. Futures product feed not validated."
        }
