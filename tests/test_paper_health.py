import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from decimal import Decimal

from crypto_market import Bar
from paper_health import local_health
from persistent_paper import PaperLedger


def clock(timestamp):
    return datetime.fromtimestamp(timestamp, timezone.utc)


class PaperHealthTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.ledger=Path(self.tmp.name)/"paper.sqlite"
        self.shadow=Path(self.tmp.name)/"shadow.json"

    def tearDown(self):
        self.tmp.cleanup()

    def test_absent_paper_account_does_not_create_file(self):
        result=local_health(self.ledger,self.shadow,now=clock(1800))
        self.assertEqual(result["status"],"NOT_INITIALIZED")
        self.assertFalse(self.ledger.exists())

    def test_fresh_existing_paper_account(self):
        with PaperLedger(self.ledger) as p:
            p.advance(Bar(900,Decimal("100"),Decimal("110"),Decimal("90"),Decimal("105"),Decimal("50")))
        result=local_health(self.ledger,self.shadow,now=clock(2000))
        self.assertEqual(result["status"],"RECENT_CANDLES")
        self.assertEqual(result["paper"]["event_counts"],{})
        self.assertEqual(result["paper"]["hypothetical_account"]["equity_usd"],"10000")

    def test_candle_due_status_independent_of_recent_data(self):
        with PaperLedger(self.ledger) as p:
            p.advance(Bar(900,Decimal("100"),Decimal("110"),Decimal("90"),Decimal("105"),Decimal("50")))
        # UTC 18:15+45 seconds: an 18:15 candle may still be publishing.
        r=local_health(self.ledger,self.shadow,now=clock(1800+45))
        self.assertEqual(r["status"],"RECENT_CANDLES")
        self.assertEqual(r["expected_candle"]["status"],"UP_TO_DATE")
        r=local_health(self.ledger,self.shadow,now=clock(2700+45))
        self.assertEqual(r["expected_candle"]["status"],"CLOSE_WITHIN_GRACE")

    def test_stale_paper_account_is_not_reported_healthy(self):
        with PaperLedger(self.ledger) as p:
            p.advance(Bar(900,Decimal("100"),Decimal("110"),Decimal("90"),Decimal("105"),Decimal("50")))
        result=local_health(self.ledger,self.shadow,now=clock(1800+3601))
        self.assertEqual(result["status"],"STALE_CANDLES")
        self.assertGreater(result["paper"]["seconds_since_processed_close"],1800)

    def test_new_ledger_has_no_paper_candles(self):
        with PaperLedger(self.ledger):
            pass
        result=local_health(self.ledger,self.shadow,now=clock(1800))
        self.assertEqual(result["status"],"NO_CANDLES")

    def test_bad_lag_threshold_rejected(self):
        with self.assertRaises(ValueError):
            local_health(self.ledger,self.shadow,max_lag_bars=0)


if __name__=="__main__":
    unittest.main()
