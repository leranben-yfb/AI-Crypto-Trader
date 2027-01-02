"""Fast flow-risk overlay reads original hypothetical BTC position without writes."""
import json
import tempfile
import unittest
from pathlib import Path
from decimal import Decimal

from crypto_market import Bar
from paper_simulator import PaperOrder
from persistent_paper import PaperLedger
from original_paper_side import inspect_original_paper_side
from live_futures_flow_research import summarize_position_flow_risk


D=Decimal


def bar(start):
    return Bar(start,D("47000"),D("47100"),D("46900"),D("47000"),D("1"))


class OriginalRiskOverlayTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.db=Path(self.temp.name)/"baseline.sqlite"

    def tearDown(self):
        self.temp.cleanup()

    def test_absent_does_not_create_original_paper_ledger(self):
        s=inspect_original_paper_side(self.db)
        self.assertEqual(s["side"],None)
        self.assertFalse(s["open_simulated_position"])
        self.assertFalse(self.db.exists())

    def test_open_original_short_is_identified_without_modifying_account(self):
        with PaperLedger(self.db) as paper:
            paper.enqueue_observed(PaperOrder("SHORT",2,D("48000"),D("45000")),
                                   signal_close=900,observed_ts=910,signal_id="original-short")
            paper.advance(bar(900))
            paper.advance(bar(1800))
            expected=paper.snapshot()
        read=inspect_original_paper_side(self.db)
        self.assertEqual(read["side"],"SHORT")
        self.assertTrue(read["open_simulated_position"])
        self.assertFalse(read["trade_authorized"])
        with PaperLedger(self.db) as paper:
            self.assertEqual(expected,paper.snapshot())

    def test_live_opposing_buy_flow_flags_original_short_research_only(self):
        position={"mode":"LOCAL_FIXED_BTC_PAPER_POSITION_READ_ONLY",
                  "open_simulated_position":True,"side":"SHORT"}
        flow={"mode":"LIVE_FUTURES_ORDER_FLOW_RESEARCH_ONLY",
              "status":"CURRENT_FUTURES_DEPTH_RESEARCH_ONLY",
              "top_n_book_quantity_imbalance":".8",
              "executed_flow_imbalance_unverified_units":".9",
              "recent_public_trade_count":10,"risk_flags":[]}
        reading=summarize_position_flow_risk(flow,position)
        self.assertEqual(reading["position_side"],"SHORT")
        self.assertIn("EXECUTED_AGGRESSOR_FLOW_OPPOSES_PAPER_POSITION",reading["risk_flags"])
        self.assertFalse(reading["stop_adjustment_authorized"])

    def test_no_mutable_paper_or_broker_import(self):
        import original_paper_side
        for attr in ("PaperLedger","RESTClient","create_order"):
            self.assertFalse(hasattr(original_paper_side,attr))


if __name__=="__main__":
    unittest.main()
