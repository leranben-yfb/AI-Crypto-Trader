"""Futures-only, no-network, no-orders Coinbase Advanced level2 integrity tests."""
import unittest
from datetime import datetime, timezone, timedelta
from decimal import Decimal

from crypto_market import PRODUCT_ID
from orderbook_flow_shadow import ShadowLevel2Book


NOW=datetime(2027,1,2,12,0,1,tzinfo=timezone.utc)


def level(side,price,qty):
    return {"side":side,"price_level":str(price),"new_quantity":str(qty),
            "event_time":"2027-01-02T12:00:00Z"}


def msg(seq,typ="snapshot",updates=None,product=PRODUCT_ID):
    if updates is None:
        updates=[level("bid",100,5),level("offer",101,3)]
    return {"channel":"l2_data","sequence_num":seq,
            "events":[{"type":typ,"product_id":product,"updates":updates}]}


class Level2ShadowTests(unittest.TestCase):
    def test_initial_futures_book_and_spread_imbalance(self):
        s=ShadowLevel2Book()
        self.assertEqual(s.ingest(msg(1))["status"],"BOOK_UPDATED")
        q=s.metrics(now=NOW)
        self.assertEqual(q["status"],"BOOK_VERIFIED_RESEARCH_ONLY")
        self.assertEqual(q["best_bid"],"100")
        self.assertEqual(q["best_ask"],"101")
        self.assertEqual(Decimal(q["top_n_level_imbalance"]),Decimal(".25"))
        self.assertFalse(q["trade_authorized"])

    def test_connection_sequence_spans_heartbeat_and_level2(self):
        s=ShadowLevel2Book()
        s.ingest({"channel":"subscriptions","sequence_num":10,"events":[]})
        s.ingest(msg(11))
        s.ingest({"channel":"heartbeats","sequence_num":12,"events":[]})
        s.ingest(msg(13,typ="update",updates=[level("bid",100,0),
                                               level("bid",100.5,2)]))
        q=s.metrics(now=NOW)
        self.assertEqual(q["best_bid"],"100.5")
        self.assertEqual(q["top_n_level_bid_quantity"],"2")

    def test_sequence_gap_invalidates_until_reconnect_and_snapshot(self):
        s=ShadowLevel2Book()
        s.ingest(msg(1))
        with self.assertRaisesRegex(ValueError,"sequence gap"):
            s.ingest(msg(3,typ="update",updates=[level("bid",100,4)]))
        self.assertEqual(s.metrics(now=NOW)["status"],"BOOK_UNVERIFIED_OR_UNSYNCED")
        with self.assertRaisesRegex(ValueError,"reset"):
            s.ingest(msg(4))
        s.reset()
        with self.assertRaisesRegex(ValueError,"before initial"):
            s.ingest(msg(1,typ="update"))
        s.reset()
        s.ingest(msg(1))
        self.assertEqual(s.metrics(now=NOW)["status"],"BOOK_VERIFIED_RESEARCH_ONLY")

    def test_wrong_spot_product_never_accepted_as_futures_book(self):
        with self.assertRaisesRegex(ValueError,"non-futures"):
            ShadowLevel2Book(product_id="BTC-USD")
        s=ShadowLevel2Book()
        with self.assertRaisesRegex(ValueError,"Unexpected level2 product"):
            s.ingest(msg(1,product="BTC-USD"))
        self.assertEqual(s.metrics(now=NOW)["status"],"BOOK_UNVERIFIED_OR_UNSYNCED")

    def test_stale_book_or_unknown_event_age_not_trade_signal(self):
        s=ShadowLevel2Book()
        s.ingest(msg(1))
        self.assertEqual(s.metrics(now=NOW+timedelta(seconds=20))["status"],
                         "BOOK_STALE_OR_CLOCK_INVALID")
        self.assertEqual(s.metrics(now=NOW-timedelta(seconds=30))["status"],
                         "BOOK_STALE_OR_CLOCK_INVALID")

    def test_empty_crossed_or_malformed_levels_fail_closed(self):
        for updates in (
            [level("bid",101,1),level("offer",100,2)],
            [level("bid",100,1)],
            [level("bid",100,1),level("offer",101,-2)],
            [level("bid",100,1),level("offer",101,"NaN")],
            [level("buy",100,1),level("offer",101,1)],
        ):
            with self.subTest(updates=updates):
                s=ShadowLevel2Book()
                with self.assertRaises(ValueError):
                    s.ingest(msg(1,updates=updates))
                self.assertEqual(s.metrics(now=NOW)["status"],"BOOK_UNVERIFIED_OR_UNSYNCED")

    def test_zero_quantity_removes_resting_price_level(self):
        s=ShadowLevel2Book()
        s.ingest(msg(1))
        with self.assertRaisesRegex(ValueError,"Empty or crossed"):
            s.ingest(msg(2,typ="update",updates=[level("bid",100,0)]))
        self.assertEqual(s.metrics(now=NOW)["status"],"BOOK_UNVERIFIED_OR_UNSYNCED")

    def test_no_broker_socket_or_paper_adapter(self):
        import orderbook_flow_shadow
        for item in ("RESTClient","WebSocketClient","create_order","PaperLedger"):
            self.assertFalse(hasattr(orderbook_flow_shadow,item))

if __name__=="__main__":
    unittest.main()
