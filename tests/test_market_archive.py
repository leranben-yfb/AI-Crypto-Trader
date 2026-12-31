"""Archive only observed Coinbase BTC candles; never overwrite conflicts."""
import sqlite3
from contextlib import closing
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from crypto_market import BAR_SECONDS
from market_archive import ingest_market_checkpoint

END=200*86400


def payload(offset=0, *, remove_middle=False):
    frames={}
    for tf,step in BAR_SECONDS.items():
        records=[]
        count=3 if tf=="15m" else 1
        for i in range(count):
            barstart=END-(count-i)*step+offset
            if tf=="15m" and remove_middle and i==1:
                continue
            records.append({"start":str(barstart),"open":"50000",
                            "high":"50025","low":"49975",
                            "close":"50010","volume":"50"})
        frames[tf]=records
    return {"schema":1,"product_id":"BIP-20DEC30-CDE",
            "research_days":1,
            "as_of_utc":datetime.fromtimestamp(END+offset,timezone.utc).isoformat(),
            "timeframes":frames}


class MarketArchiveTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.path=Path(self.tmp.name)/"candles.sqlite"

    def tearDown(self):
        self.tmp.cleanup()

    def ingest(self,source):
        return ingest_market_checkpoint(source,archive_path=self.path)

    def test_initial_history_archived_and_replay_idempotent(self):
        first=self.ingest(payload())
        self.assertEqual(first["new_candles"]["15m"],3)
        self.assertEqual(first["latest_contiguous_15m_candles"],3)
        second=self.ingest(payload())
        self.assertEqual(second["new_candles"]["15m"],0)
        self.assertEqual(second["timeframe_coverage"]["15m"]["saved_candles"],3)

    def test_appending_new_15m_candle_without_erasing_old(self):
        self.ingest(payload())
        # Next checkpoint overlaps old latest 2 15m bars and introduces one.
        later=payload(offset=900)
        # A new 15m close does NOT advance a completed 1h, 4h or daily
        # bar. Keep higher-timeframe source candles on their true UTC grids.
        for tf in ("1h", "4h", "1d"):
            later["timeframes"][tf]=payload()["timeframes"][tf]
        out=self.ingest(later)
        self.assertEqual(out["new_candles"]["15m"],1)
        self.assertEqual(out["timeframe_coverage"]["15m"]["saved_candles"],4)
        self.assertEqual(out["latest_contiguous_15m_candles"],4)

    def test_conflicting_overlap_is_refused_without_any_partial_write(self):
        self.ingest(payload())
        new=payload(offset=900)
        # First timeframe will append the new 15m candle. A later
        # conflicting 1h timeframe must roll back that append as well.
        new["timeframes"]["1h"][0]["high"]="50050"
        # For 1h new offset 900 makes timestamp unaligned; use 1h
        # aligned offset and force a 1h overlap instead.
        new["timeframes"]["1h"]=[dict(payload()["timeframes"]["1h"][0])]
        new["timeframes"]["1h"][0]["high"]="50050"
        for tf in ("4h","1d"):
            new["timeframes"][tf]=payload()["timeframes"][tf]
        with self.assertRaisesRegex(ValueError,"Conflicting overlapping"):
            self.ingest(new)
        with closing(sqlite3.connect(self.path)) as db:
            count=db.execute("SELECT COUNT(*) FROM market_candles WHERE timeframe='15m'").fetchone()[0]
        self.assertEqual(count,3)

    def test_market_gap_explicit_not_interpolated(self):
        result=self.ingest(payload(remove_middle=True))
        self.assertEqual(result["new_candles"]["15m"],2)
        self.assertEqual(result["historical_missing_15m_candles_between_saved_records"],1)
        self.assertEqual(result["latest_contiguous_15m_candles"],1)

    def test_invalid_contract_rejected_before_db_created(self):
        source=payload()
        source["product_id"]="BTC-USD"
        with self.assertRaisesRegex(ValueError,"Unexpected BTC"):
            self.ingest(source)
        self.assertFalse(self.path.exists())

    def test_no_sdk_or_real_order_support(self):
        import market_archive
        self.assertFalse(hasattr(market_archive,"RESTClient"))
        self.assertFalse(hasattr(market_archive,"create_order"))
        self.assertFalse(hasattr(market_archive,"PaperLedger"))


if __name__=="__main__":
    unittest.main()
