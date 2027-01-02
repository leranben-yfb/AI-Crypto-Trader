"""Live-streamed Coinbase Advanced Trade public FUTURES flow research state.

This is a deterministic parser/monitor only, not the transport or trade
execution. A fresh validated same-contract level2 SNAPSHOT + current continuous
updates is the sole authorization to label market depth usable. Wrong-product
spot data can never be silently substituted.

Coinbase market_trades.side represents MAKER side: maker BUY means an
aggressive SELL, maker SELL means aggressive BUY. Market-trade snapshots are
not contemporaneous flow; they are explicitly excluded from signed volume.
This is descriptive risk research, NEVER a stop/size/order instruction.
"""
from __future__ import annotations
from collections import deque
from datetime import datetime, timezone
from decimal import Decimal
from crypto_market import PRODUCT_ID
from orderbook_flow_shadow import ShadowLevel2Book, _value, _time


class FuturesFlowResearch:
    def __init__(self, *, product_id: str=PRODUCT_ID,
                 max_trade_events: int=2000):
        if product_id!=PRODUCT_ID or type(max_trade_events) is not int or not 10<=max_trade_events<=20000:
            raise ValueError("Unverified futures product or flow record bound")
        self.product_id=product_id
        self.book=ShadowLevel2Book(product_id)
        self.trades=deque(maxlen=max_trade_events)
        self.last_trade_time=None
        self.last_receive_at=None
        self.trade_snapshots_skipped=0
        self.live_trade_count=0
        self.sequence_errors=0
        self.subscription_errors=0
        self.market_data_verified=False

    def reset(self) -> None:
        self.book.reset()
        self.trades.clear()
        self.last_trade_time=None
        self.last_receive_at=None
        self.market_data_verified=False

    def ingest(self, envelope: dict, *, received_at: datetime) -> dict:
        if (received_at.tzinfo is None or received_at.utcoffset().total_seconds()!=0):
            raise ValueError("UTC receive clock required")
        if not isinstance(envelope,dict):
            raise ValueError("Malformed public WebSocket message")
        if envelope.get("channel")=="error" or envelope.get("type")=="error":
            self.subscription_errors+=1
            raise ValueError("Public feed error; no verified same-futures-product data")
        try:
            result=self.book.ingest(envelope)
        except ValueError:
            self.sequence_errors+=1
            self.market_data_verified=False
            raise
        channel=envelope.get("channel")
        if channel=="l2_data":
            current=self.book.metrics(now=received_at)
            if current["status"]=="BOOK_VERIFIED_RESEARCH_ONLY":
                self.market_data_verified=True
        elif channel=="market_trades":
            events=envelope.get("events")
            if not isinstance(events,list):
                raise ValueError("Malformed public trade batch")
            for event in events:
                if not isinstance(event,dict) or event.get("type") not in ("snapshot","update"):
                    raise ValueError("Malformed public trade event")
                items=event.get("trades")
                if not isinstance(items,list):
                    raise ValueError("Malformed public trade payload")
                for item in items:
                    if not isinstance(item,dict) or item.get("product_id")!=self.product_id:
                        raise ValueError("Trade belongs to an unexpected product")
                    price=_value(item.get("price"))
                    quantity=_value(item.get("size"))
                    maker=item.get("side")
                    timestamp=_time(item.get("time"))
                    if maker not in ("BUY","SELL"):
                        raise ValueError("Invalid public trade maker side")
                    # Market_trades side is maker side; aggression is OPPOSITE.
                    if event["type"]=="snapshot":
                        self.trade_snapshots_skipped+=1
                        continue
                    if timestamp>received_at or (
                            self.last_trade_time is not None and
                            timestamp<self.last_trade_time):
                        raise ValueError("Public trade timestamps are invalid or regress")
                    self.trades.append((timestamp,quantity,price,
                                        "SELL" if maker=="BUY" else "BUY"))
                    self.live_trade_count+=1
                    self.last_trade_time=timestamp
        self.last_receive_at=received_at
        return {"status":result["status"],"trade_authorized":False}

    def inspect(self, *, now: datetime, book_stale_seconds: int=10,
                trade_window_seconds: int=60) -> dict:
        if now.tzinfo is None or now.utcoffset().total_seconds()!=0:
            raise ValueError("Futures research snapshot must use UTC")
        if type(trade_window_seconds) is not int or not 5<=trade_window_seconds<=900:
            raise ValueError("Invalid public market trade research window")
        book=self.book.metrics(now=now,stale_seconds=book_stale_seconds)
        base={"mode":"LIVE_FUTURES_ORDER_FLOW_RESEARCH_ONLY",
              "trade_authorized":False,
              "market_data_product_id":self.product_id,
              "depth_status":book["status"],
              "contract_book_confirmed_this_connection":self.market_data_verified,
              "sequence_failure_count":self.sequence_errors,
              "subscription_failure_count":self.subscription_errors,
              "public_trade_update_count":self.live_trade_count,
              "public_trade_snapshot_rows_ignored":self.trade_snapshots_skipped,
              "side_semantics":"Coinbase maker side reversed for taker aggression",
              "risk_only":True}
        if book["status"]!="BOOK_VERIFIED_RESEARCH_ONLY":
            return {**base,"status":"NO_TRUSTED_LIVE_FUTURES_DEPTH",
                    "risk_flags":["UNVERIFIED_OR_STALE_FUTURES_BOOK"],
                    "risk_valid_for_decisions":False}
        cutoff=now.timestamp()-trade_window_seconds
        buy=Decimal(0)
        sell=Decimal(0)
        recent=0
        for ts,quantity,price,aggressor in self.trades:
            if ts.timestamp()<cutoff or ts>now:
                continue
            # Descriptive traded BTC/contract size only. Do NOT call
            # volume USD or BTC without verifying exchange futures units.
            recent+=1
            if aggressor=="BUY":
                buy+=quantity
            else:
                sell+=quantity
        total=buy+sell
        ratio=str((buy-sell)/total) if total else None
        last_trade_age=((now-self.last_trade_time).total_seconds()
                        if self.last_trade_time else None)
        flags=[]
        if Decimal(book["spread_bps"])>Decimal("20"):
            flags.append("WIDE_SPREAD_RESEARCH_THRESHOLD")
        if abs(Decimal(book["top_n_level_imbalance"]))>Decimal(".6"):
            flags.append("EXTREME_RESTING_DEPTH_IMBALANCE")
        if total==0 or last_trade_age is None or last_trade_age>trade_window_seconds:
            flags.append("INSUFFICIENT_CURRENT_EXECUTED_FLOW")
        return {**base, "status":"CURRENT_FUTURES_DEPTH_RESEARCH_ONLY",
                "risk_valid_for_decisions":False,
                "best_bid":book["best_bid"],"best_ask":book["best_ask"],
                "spread_bps":book["spread_bps"],
                "top_n_book_quantity_imbalance":book["top_n_level_imbalance"],
                "top_n_bid_levels_quantity":book["top_n_level_bid_quantity"],
                "top_n_ask_levels_quantity":book["top_n_level_ask_quantity"],
                "trade_window_seconds":trade_window_seconds,
                "recent_public_trade_count":recent,
                "aggressive_buy_quantity_unverified_units":str(buy),
                "aggressive_sell_quantity_unverified_units":str(sell),
                "executed_flow_imbalance_unverified_units":ratio,
                "risk_flags":flags,
                "book_event_age_seconds":book["age_seconds"],
                "last_public_trade_age_seconds":last_trade_age,
                "important":"Same-futures-product public market research ONLY. Feed not validated for trade entry/stop changes or realized profitability."}


def summarize_position_flow_risk(flow: dict, position: dict) -> dict:
    """Descriptive real-time futures flow warnings for an open PAPER position.

    Never sends a command to the paper account. No numeric trade threshold in
    this prototype is a calibrated predictive signal or permission to adjust a
    protective stop. Only a fully verified same-futures-product book qualifies.
    """
    out={"mode":"PAPER_POSITION_LIVE_FLOW_ALERTS_ONLY",
         "trade_authorized":False,"stop_adjustment_authorized":False,
         "risk_flags":[],"position_side":None,
         "status":"INSUFFICIENT_VERIFIED_FUTURES_FLOW"}
    if flow.get("mode")!="LIVE_FUTURES_ORDER_FLOW_RESEARCH_ONLY":
        raise ValueError("Unrecognized futures flow research report")
    if position.get("mode") not in ("ADAPTIVE_BTC_RESEARCH_STATUS_ONLY",
                                    "LOCAL_FIXED_BTC_PAPER_POSITION_READ_ONLY"):
        raise ValueError("Unrecognized local hypothetical position report")
    if position.get("open_simulated_position") is not True:
        return {**out,"status":"NO_OPEN_ADAPTIVE_PAPER_POSITION"}
    side=position.get("side")
    if side not in ("LONG","SHORT"):
        raise ValueError("Invalid current adaptive paper side")
    flags=list(flow.get("risk_flags",[]))
    if flow.get("status")!="CURRENT_FUTURES_DEPTH_RESEARCH_ONLY":
        return {**out,"position_side":side,
                "risk_flags":flags+["NO_VALIDATED_PRODUCT_MATCHED_BOOK"],
                "status":"INSUFFICIENT_VERIFIED_FUTURES_FLOW"}
    # Only flag extreme descriptive imbalances, not trigger orders.
    resting=Decimal(flow["top_n_book_quantity_imbalance"])
    if ((side=="LONG" and resting<Decimal("-.6")) or
        (side=="SHORT" and resting>Decimal(".6"))):
        flags.append("RESTING_BOOK_IMBALANCE_OPPOSES_PAPER_POSITION")
    signed=flow.get("executed_flow_imbalance_unverified_units")
    if (signed is not None and flow.get("recent_public_trade_count",0)>=5):
        imbalance=Decimal(signed)
        if ((side=="LONG" and imbalance<Decimal("-.6")) or
            (side=="SHORT" and imbalance>Decimal(".6"))):
            flags.append("EXECUTED_AGGRESSOR_FLOW_OPPOSES_PAPER_POSITION")
    return {**out,"status":"DESCRIPTIVE_LIVE_FLOW_RISK_OBSERVED",
            "position_side":side,"risk_flags":flags}
