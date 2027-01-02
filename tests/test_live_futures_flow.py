"""Public-only BTC futures order book and aggressive tape research tests."""
import json
import tempfile
import unittest
from datetime import datetime,timezone,timedelta
from decimal import Decimal
from pathlib import Path
from unittest.mock import Mock

from crypto_market import PRODUCT_ID
from live_futures_flow_research import FuturesFlowResearch, summarize_position_flow_risk
from run_live_futures_flow import supervise_stream, subscribe_messages, PUBLIC_HOST


T=datetime(2027,1,2,14,0,1,tzinfo=timezone.utc)


def envelope(seq,channel="l2_data",kind="snapshot",product=PRODUCT_ID):
    if channel=="l2_data":
        events=[{"type":kind,"product_id":product,"updates":[
            {"side":"bid","price_level":"47000","new_quantity":"5",
             "event_time":"2027-01-02T14:00:00Z"},
            {"side":"offer","price_level":"47001","new_quantity":"3",
             "event_time":"2027-01-02T14:00:00Z"}]}]
    elif channel=="market_trades":
        events=[{"type":kind,"trades":[
            {"product_id":product,"trade_id":"123","side":"SELL",
             "price":"47000.5","size":"2","time":"2027-01-02T14:00:00Z"},
            {"product_id":product,"trade_id":"124","side":"BUY",
             "price":"47000.5","size":"1","time":"2027-01-02T14:00:00Z"}]}]
    else:
        events=[]
    return {"channel":channel,"sequence_num":seq,"events":events}


class FlowResearchTests(unittest.TestCase):
    def test_same_contract_book_verified_and_market_trade_maker_side_reversed(self):
        state=FuturesFlowResearch()
        state.ingest(envelope(1),received_at=T)
        state.ingest(envelope(2,"market_trades","snapshot"),received_at=T)
        self.assertEqual(state.inspect(now=T)["public_trade_snapshot_rows_ignored"],2)
        self.assertIsNone(state.inspect(now=T)["executed_flow_imbalance_unverified_units"])
        state.ingest(envelope(3,"market_trades","update"),received_at=T)
        reading=state.inspect(now=T)
        self.assertEqual(reading["status"],"CURRENT_FUTURES_DEPTH_RESEARCH_ONLY")
        self.assertEqual(reading["recent_public_trade_count"],2)
        self.assertEqual(reading["aggressive_buy_quantity_unverified_units"],"2")
        self.assertEqual(reading["aggressive_sell_quantity_unverified_units"],"1")
        self.assertEqual(Decimal(reading["executed_flow_imbalance_unverified_units"]),Decimal(1)/3)
        self.assertEqual(reading["spread_bps"],str(Decimal(1)/Decimal("47000.5")*10000))
        self.assertFalse(reading["risk_valid_for_decisions"])
        self.assertFalse(reading["trade_authorized"])

    def test_market_trades_only_never_claims_verified_book(self):
        s=FuturesFlowResearch()
        s.ingest(envelope(1,"market_trades","update"),received_at=T)
        r=s.inspect(now=T)
        self.assertEqual(r["status"],"NO_TRUSTED_LIVE_FUTURES_DEPTH")
        self.assertFalse(r["contract_book_confirmed_this_connection"])

    def test_spot_product_not_accepted_as_us_futures(self):
        s=FuturesFlowResearch()
        with self.assertRaisesRegex(ValueError,"[Uu]nexpected .*product"):
            s.ingest(envelope(1,product="BTC-USD"),received_at=T)
        s.reset()
        s.ingest(envelope(1),received_at=T)
        with self.assertRaisesRegex(ValueError,"unexpected product"):
            s.ingest(envelope(2,"market_trades",product="BTC-USD"),received_at=T)

    def test_sequence_gap_reconnect_invalidates_book_and_recent_flow(self):
        s=FuturesFlowResearch()
        s.ingest(envelope(1),received_at=T)
        s.ingest(envelope(2,"market_trades","update"),received_at=T)
        with self.assertRaisesRegex(ValueError,"sequence gap"):
            s.ingest(envelope(4),received_at=T)
        self.assertEqual(s.inspect(now=T)["depth_status"],"BOOK_UNVERIFIED_OR_UNSYNCED")
        s.reset()
        self.assertFalse(s.inspect(now=T)["contract_book_confirmed_this_connection"])
        self.assertEqual(len(s.trades),0)
        s.ingest(envelope(1),received_at=T)
        self.assertEqual(s.inspect(now=T)["depth_status"],"BOOK_VERIFIED_RESEARCH_ONLY")

    def test_stale_book_invalid_even_when_trades_are_recent(self):
        s=FuturesFlowResearch()
        s.ingest(envelope(1),received_at=T)
        s.ingest(envelope(2,"market_trades","update"),received_at=T)
        r=s.inspect(now=T+timedelta(seconds=40))
        self.assertEqual(r["status"],"NO_TRUSTED_LIVE_FUTURES_DEPTH")

    def test_subscription_error_and_bad_trade_price_fail_closed(self):
        s=FuturesFlowResearch()
        with self.assertRaisesRegex(ValueError,"Public feed error"):
            s.ingest({"channel":"error","message":"unsupported product"},received_at=T)
        s.reset()
        s.ingest(envelope(1),received_at=T)
        bad=envelope(2,"market_trades")
        bad["events"][0]["trades"][0]["price"]="NaN"
        with self.assertRaisesRegex(ValueError,"Invalid"):
            s.ingest(bad,received_at=T)

    def test_only_exact_futures_public_subscriptions_allowed_no_jwt(self):
        messages=subscribe_messages()
        self.assertEqual([x["channel"] for x in messages],
                         ["level2","market_trades","heartbeats"])
        self.assertEqual({tuple(x["product_ids"]) for x in messages
                          if x["channel"]!="heartbeats"}, {(PRODUCT_ID,)})
        self.assertNotIn("product_ids", messages[-1])
        self.assertTrue(PUBLIC_HOST.startswith("wss://"))
        self.assertFalse(any("jwt" in x or "key" in x for x in messages))
        with self.assertRaisesRegex(ValueError,"exact"):
            subscribe_messages("BTC-USD")

    def test_transport_uses_injected_public_socket_and_writes_sanitized_status(self):
        class Socket:
            def __init__(self):
                self.sent=[]
                self.received=[json.dumps(envelope(1)),json.dumps(envelope(2,"market_trades","update"))]
                self.closed=False
            def send(self,message): self.sent.append(json.loads(message))
            def recv(self): return self.received.pop(0)
            def close(self): self.closed=True
        sock=Socket()
        with tempfile.TemporaryDirectory() as folder:
            status=Path(folder)/"flow.json"
            result=supervise_stream(status_path=status,max_sessions=1,
                max_messages=2,connect=lambda:sock,clock=lambda:T,
                samples_path=Path(folder)/"samples.sqlite",
                emit=lambda *a,**k:None)
            self.assertTrue(sock.closed)
            self.assertEqual(sock.sent,list(subscribe_messages()))
            self.assertEqual(result["status"],"CURRENT_FUTURES_DEPTH_RESEARCH_ONLY")
            self.assertEqual(result["stream_state"],"BOUNDED_PUBLIC_STREAM_FINISHED")
            self.assertEqual(result["public_trade_update_count"],2)
            from live_flow_sample_archive import inspect_sample_archive
            coverage=inspect_sample_archive(Path(folder)/"samples.sqlite")
            self.assertGreaterEqual(coverage["samples"],3)
            saved=json.loads(status.read_text(encoding="utf-8"))
            self.assertEqual(saved,result)
            self.assertNotIn("trade_id",status.read_text())
            self.assertFalse(saved["trade_authorized"])

    def test_unverified_same_product_snapshot_never_substitutes_spot(self):
        class Socket:
            def __init__(self): self.sent=[];self.count=0
            def send(self,item): self.sent.append(json.loads(item))
            def recv(self):
                self.count+=1
                if self.count==1:
                    return json.dumps({"channel":"error","type":"error",
                                       "message":"product not supported"})
                return None
            def close(self): pass
        with tempfile.TemporaryDirectory() as folder:
            result=supervise_stream(status_path=Path(folder)/"flow.json",
                max_sessions=1,connect=lambda:Socket(),clock=lambda:T,
                samples_path=Path(folder)/"samples.sqlite",
                emit=lambda *a,**kw:None)
        self.assertEqual(result["stream_state"],"PUBLIC_FUTURES_PROBE_COMPLETED")
        self.assertEqual(result["status"],"NO_TRUSTED_LIVE_FUTURES_DEPTH")
        self.assertFalse(result["contract_book_confirmed_this_connection"])

    def test_websocket_client_custom_exception_is_sanitized_and_retried(self):
        SocketClosed=type("WebSocketConnectionClosedException",(Exception,),{})
        class Socket:
            def send(self, message):
                pass
            def recv(self):
                raise SocketClosed("wss://site.example/?private=DO_NOT_LEAK")
            def close(self):
                pass
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/"public_status.json"
            result=supervise_stream(status_path=path,
                samples_path=Path(directory)/"public_samples.sqlite",
                max_sessions=1,connect=lambda:Socket(),clock=lambda:T,
                emit=lambda *a,**kw:None)
            text=path.read_text(encoding="utf-8")
        self.assertEqual(result["stream_state"],"PUBLIC_FUTURES_PROBE_COMPLETED")
        self.assertEqual(result["status"],"NO_TRUSTED_LIVE_FUTURES_DEPTH")
        self.assertNotIn("DO_NOT_LEAK",text)
        self.assertEqual(result["last_error_code"],"SOCKET_CLOSED")
        self.assertEqual(result["last_sanitized_failure"]["error_stage"],"RECEIVE")

    def test_open_short_gets_descriptive_adverse_flow_warning_not_stop_command(self):
        position={"mode":"ADAPTIVE_BTC_RESEARCH_STATUS_ONLY",
                  "open_simulated_position":True,"side":"SHORT"}
        flow={"mode":"LIVE_FUTURES_ORDER_FLOW_RESEARCH_ONLY",
              "status":"CURRENT_FUTURES_DEPTH_RESEARCH_ONLY",
              "top_n_book_quantity_imbalance":".78",
              "executed_flow_imbalance_unverified_units":".85",
              "recent_public_trade_count":7,"risk_flags":[]}
        result=summarize_position_flow_risk(flow,position)
        self.assertIn("RESTING_BOOK_IMBALANCE_OPPOSES_PAPER_POSITION",result["risk_flags"])
        self.assertIn("EXECUTED_AGGRESSOR_FLOW_OPPOSES_PAPER_POSITION",result["risk_flags"])
        self.assertFalse(result["trade_authorized"])
        self.assertFalse(result["stop_adjustment_authorized"])

    def test_missing_same_contract_depth_never_claims_usable_position_warning(self):
        position={"mode":"ADAPTIVE_BTC_RESEARCH_STATUS_ONLY",
                  "open_simulated_position":True,"side":"LONG"}
        flow={"mode":"LIVE_FUTURES_ORDER_FLOW_RESEARCH_ONLY",
              "status":"NO_TRUSTED_LIVE_FUTURES_DEPTH",
              "risk_flags":["UNVERIFIED_OR_STALE_FUTURES_BOOK"]}
        result=summarize_position_flow_risk(flow,position)
        self.assertEqual(result["status"],"INSUFFICIENT_VERIFIED_FUTURES_FLOW")
        self.assertIn("NO_VALIDATED_PRODUCT_MATCHED_BOOK",result["risk_flags"])

    def test_stream_does_not_import_private_broker_sdk_or_paper_writer(self):
        import run_live_futures_flow
        import live_futures_flow_research
        for module in (run_live_futures_flow,live_futures_flow_research):
            for attribute in ("RESTClient","PaperLedger","create_order","modify_order"):
                self.assertFalse(hasattr(module,attribute))


if __name__=="__main__":
    unittest.main()
