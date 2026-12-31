"""Long-term archive exporter only releases complete historical bars and warmups."""
import sqlite3
from contextlib import closing
import tempfile
import unittest
from datetime import datetime,timezone
from pathlib import Path

from crypto_market import BAR_SECONDS
from historical_backtest import run_backtest
from market_archive import ingest_market_checkpoint
from market_archive_export import archive_history

END=200*86400
WARMUPS={"15m":4,"1h":6,"4h":19,"1d":101}


def history():
    frames={}
    for tf,step in BAR_SECONDS.items():
        count=WARMUPS[tf]*86400//step
        frames[tf]=[]
        for i in range(count):
            start=END-(count-i)*step
            frames[tf].append({"start":str(start),"open":"50000",
                               "high":"50025","low":"49975",
                               "close":"50005","volume":"10"})
    return {"schema":1,"product_id":"BIP-20DEC30-CDE",
            "research_days":1,
            "as_of_utc":datetime.fromtimestamp(END,timezone.utc).isoformat(),
            "timeframes":frames}


class MarketArchiveExportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        cls.path=Path(cls.tmp.name)/"archive.sqlite"
        ingest_market_checkpoint(history(),archive_path=cls.path)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_full_observed_archive_replay_without_lookahead(self):
        exported=archive_history(self.path,research_days=1)
        self.assertEqual(exported["research_days"],1)
        self.assertEqual(len([b for b in exported["timeframes"]["15m"]
                              if int(b["start"]) >= END-86400]),96)
        self.assertEqual(run_backtest(exported)["bars_processed"],96)

    def test_explicit_future_asof_refuses_unobserved_candle(self):
        future=datetime.fromtimestamp(END+900,timezone.utc).isoformat()
        with self.assertRaisesRegex(ValueError,"incomplete"):
            archive_history(self.path,research_days=1,as_of_utc=future)

    def test_nonexistent_archive_is_not_created(self):
        absent=Path(self.tmp.name)/"missing.sqlite"
        with self.assertRaisesRegex(ValueError,"not initialized"):
            archive_history(absent)
        self.assertFalse(absent.exists())

    def test_missing_execution_period_fails_closed(self):
        # Copy the archive and delete one execution bar to simulate damaged
        # observed history; never mutate the original shared test fixture.
        damaged=Path(self.tmp.name)/"execution_missing.sqlite"
        with closing(sqlite3.connect(self.path)) as src, closing(sqlite3.connect(damaged)) as dest:
            src.backup(dest)
            dest.execute("DELETE FROM market_candles WHERE timeframe='15m' AND bar_start=?",
                         (END-1800,))
            dest.commit()
        with self.assertRaisesRegex(ValueError,"incomplete"):
            archive_history(damaged,research_days=1)

    def test_missing_daily_warmup_fails_closed(self):
        damaged=Path(self.tmp.name)/"daily_missing.sqlite"
        with closing(sqlite3.connect(self.path)) as src, closing(sqlite3.connect(damaged)) as dest:
            src.backup(dest)
            dest.execute("DELETE FROM market_candles WHERE timeframe='1d' AND bar_start<?",
                         (END-30*86400,))
            dest.commit()
        with self.assertRaisesRegex(ValueError,"indicator warmup"):
            archive_history(damaged,research_days=1)

    def test_reject_invalid_research_days_or_timezone(self):
        with self.assertRaises(ValueError):
            archive_history(self.path,research_days=91)
        with self.assertRaises(ValueError):
            archive_history(self.path,research_days=0)
        with self.assertRaises(ValueError):
            archive_history(self.path,research_days=1,as_of_utc="2026-12-31T00:00:00")

    def test_archive_cli_can_compare_fixed_research_candidates(self):
        from unittest.mock import patch
        from io import StringIO
        import run_archive_backtest
        with patch("run_archive_backtest.archive_history", return_value={"schema":1}), \
             patch("run_archive_backtest.compare_fixed_models",
                   return_value={"mode":"OFFLINE_FIXED_BTC_HYPOTHESIS_COMPARISON",
                                 "trade_authorized":False}) as compare, \
             patch("sys.argv",["run_archive_backtest.py","--compare-candidates",
                               "--days","1"]), \
             patch("sys.stdout",new_callable=StringIO) as out:
            self.assertEqual(run_archive_backtest.main(),0)
        compare.assert_called_once()
        self.assertIn("OFFLINE_FIXED_BTC_HYPOTHESIS_COMPARISON",out.getvalue())

    def test_archive_cli_prevents_conflicting_study_modes(self):
        from unittest.mock import patch
        import run_archive_backtest
        with patch("sys.argv",["run_archive_backtest.py",
                               "--compare-candidates","--include-cost-stress"]):
            with self.assertRaises(SystemExit) as error:
                run_archive_backtest.main()
        self.assertEqual(error.exception.code,2)

    def test_no_coinbase_or_broker_calls(self):
        import market_archive_export
        self.assertFalse(hasattr(market_archive_export,"RESTClient"))
        self.assertFalse(hasattr(market_archive_export,"create_order"))
        self.assertFalse(hasattr(market_archive_export,"PaperLedger"))


if __name__=="__main__":
    unittest.main()
