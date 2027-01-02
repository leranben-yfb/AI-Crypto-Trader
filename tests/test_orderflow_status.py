"""No brokerage controls or stale cached market depth may be reported live."""
import json
import tempfile
import unittest
from datetime import datetime,timezone,timedelta
from pathlib import Path
from unittest.mock import patch

from crypto_market import PRODUCT_ID
from run_orderflow_status import inspect_stream_status,main


T=datetime(2027,1,2,14,0,5,tzinfo=timezone.utc)


def report():
    return {"mode":"LIVE_FUTURES_ORDER_FLOW_RESEARCH_ONLY",
            "trade_authorized":False,"market_data_product_id":PRODUCT_ID,
            "contract_book_confirmed_this_connection":True,
            "stream_state":"VERIFIED_FUTURES_BOOK_STREAM",
            "depth_status":"BOOK_VERIFIED_RESEARCH_ONLY",
            "updated_at_utc":"2027-01-02T14:00:00+00:00",
            "session_connection_attempts":1,
            "processed_public_ws_envelopes":100,
            "best_bid":"47000","best_ask":"47001",
            "spread_bps":".2",
            "top_n_book_quantity_imbalance":".35",
            "executed_flow_imbalance_unverified_units":"-.2",
            "open_paper_position_flow_risk":{"risk_flags":["WIDE_SPREAD_RESEARCH_THRESHOLD"]}}


class FlowStatusTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.file=Path(self.temp.name)/"flow.json"

    def tearDown(self):
        self.temp.cleanup()

    def save(self,record):
        self.file.write_text(json.dumps(record),encoding="utf-8")

    def test_never_creates_file_on_inspection(self):
        out=inspect_stream_status(self.file,now=T)
        self.assertEqual(out["status"],"NOT_STARTED")
        self.assertFalse(self.file.exists())
        self.assertFalse(out["trade_authorized"])

    def test_genuine_current_report_verified_and_position_alerts(self):
        self.save(report())
        out=inspect_stream_status(self.file,now=T)
        self.assertEqual(out["status"],"FRESH_VERIFIED_FUTURES_BOOK_RESEARCH_ONLY")
        self.assertEqual(out["best_bid"],"47000")
        self.assertEqual(out["best_ask"],"47001")
        self.assertIn("WIDE_SPREAD_RESEARCH_THRESHOLD",out["live_paper_risk_flags"])
        self.assertFalse(out["trade_authorized"])

    def test_cache_cannot_claim_fresh_after_20_seconds(self):
        self.save(report())
        out=inspect_stream_status(self.file,now=T+timedelta(seconds=30))
        self.assertEqual(out["status"],"UNVERIFIED_OR_STALE_LIVE_FUTURES_FEED")
        self.assertIsNone(out["best_bid"])
        self.assertIn("UNVERIFIED_OR_STALE_FUTURES_FEED",out["live_paper_risk_flags"])

    def test_unverified_channel_not_reported_as_useful_futures_book(self):
        fake=report()
        fake["stream_state"]="UNVERIFIED_PUBLIC_FEED_RETRYING"
        self.save(fake)
        self.assertNotEqual(inspect_stream_status(self.file,now=T)["status"],
                            "FRESH_VERIFIED_FUTURES_BOOK_RESEARCH_ONLY")

    def test_spot_product_and_trade_permission_rejected(self):
        fake=report()
        fake["market_data_product_id"]="BTC-USD"
        self.save(fake)
        with self.assertRaisesRegex(ValueError,"Unrecognized"):
            inspect_stream_status(self.file,now=T)
        fake=report()
        fake["trade_authorized"]=True
        self.save(fake)
        with self.assertRaisesRegex(ValueError,"Unrecognized"):
            inspect_stream_status(self.file,now=T)

    def test_offline_cli_does_not_modify_saved_feed(self):
        self.save(report())
        before=self.file.read_bytes()
        from unittest.mock import patch
        import io
        with patch("sys.argv",["run_orderflow_status.py","--status-path",str(self.file),"--json"]), \\
             patch("sys.stdout",new_callable=io.StringIO) as printed:
            self.assertEqual(main(),0)
        self.assertEqual(before,self.file.read_bytes())
        data=json.loads(printed.getvalue())
        self.assertEqual(data["mode"],"LIVE_FUTURES_FLOW_STATUS_INSPECTION_ONLY")


if __name__=="__main__":
    unittest.main()
