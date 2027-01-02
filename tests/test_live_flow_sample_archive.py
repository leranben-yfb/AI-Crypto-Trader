"""Persistent actual public-market-only futures depth samples with no account data."""
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from contextlib import closing

from crypto_market import PRODUCT_ID
from live_flow_sample_archive import append_market_research_sample,inspect_sample_archive


def sample():
    return {
        "mode":"LIVE_FUTURES_ORDER_FLOW_RESEARCH_ONLY",
        "trade_authorized":False,
        "market_data_product_id":PRODUCT_ID,
        "updated_at_utc":"2027-01-02T14:00:00+00:00",
        "stream_state":"VERIFIED_FUTURES_BOOK_STREAM",
        "depth_status":"BOOK_VERIFIED_RESEARCH_ONLY",
        "status":"CURRENT_FUTURES_DEPTH_RESEARCH_ONLY",
        "best_bid":"47000","best_ask":"47001",
        "top_n_book_quantity_imbalance":".2",
        "session_connection_attempts":1,
        "private_api_token":"THIS_MUST_NEVER_BE_PERSISTED",
        "public_trade_update_count":5,
        "open_paper_position_flow_risk":{
            "mode":"PAPER_POSITION_LIVE_FLOW_ALERTS_ONLY",
            "trade_authorized":False,
            "risk_flags":["CURRENT_MARKET_RISK"],
            "position_side":"SHORT",
            "status":"DESCRIPTIVE_LIVE_FLOW_RISK_OBSERVED",
            "private_user_id":"DO_NOT_SAVE"}
    }


class LiveFlowArchiveTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.path=Path(self.tmp.name)/"public_flow.sqlite"

    def tearDown(self):
        self.tmp.cleanup()

    def test_absent_archive_does_not_get_created_by_reader(self):
        report=inspect_sample_archive(self.path)
        self.assertEqual(report["status"],"NO_REAL_SAMPLES")
        self.assertFalse(self.path.exists())

    def test_public_flow_samples_saved_safely_without_secrets_or_paper_data(self):
        s=sample()
        append_market_research_sample(self.path,s)
        append_market_research_sample(self.path,{**s,"updated_at_utc":"2027-01-02T14:00:05+00:00"})
        result=inspect_sample_archive(self.path)
        self.assertEqual(result["samples"],2)
        self.assertEqual(result["verified_stream_samples"],2)
        self.assertFalse(result["trade_authorized"])
        with closing(sqlite3.connect(str(self.path))) as conn:
            raw=[r[0] for r in conn.execute(
                "SELECT summary_json FROM public_futures_samples ORDER BY id")]
        self.assertTrue(all("DO_NOT_SAVE" not in x and
                            "THIS_MUST_NEVER_BE_PERSISTED" not in x for x in raw))
        obj=json.loads(raw[0])
        self.assertEqual(obj["paper_risk_flags"],["CURRENT_MARKET_RISK"])
        self.assertEqual(obj["paper_side"],"SHORT")
        self.assertEqual(obj["market_data_product_id"],PRODUCT_ID)

    def test_spot_substitution_and_trading_authority_rejected_without_file(self):
        s=sample()
        s["market_data_product_id"]="BTC-USD"
        with self.assertRaisesRegex(ValueError,"Untrusted"):
            append_market_research_sample(self.path,s)
        s=sample()
        s["trade_authorized"]=True
        with self.assertRaisesRegex(ValueError,"Untrusted"):
            append_market_research_sample(self.path,s)
        self.assertFalse(self.path.exists())

    def test_invalid_paper_risk_state_never_saved(self):
        s=sample()
        s["open_paper_position_flow_risk"]["trade_authorized"]=True
        with self.assertRaisesRegex(ValueError,"Unsafe"):
            append_market_research_sample(self.path,s)

    def test_no_broker_or_mutable_paper_adapter(self):
        import live_flow_sample_archive
        for field in ("RESTClient","PaperLedger","create_order","modify_order"):
            self.assertFalse(hasattr(live_flow_sample_archive,field))


if __name__=="__main__":
    unittest.main()
