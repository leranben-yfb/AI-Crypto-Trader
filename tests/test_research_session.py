"""Combined research session never duplicates monitors or claims atomicity."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from paper_heartbeat import inspect_heartbeat
from run_research_session import run_research_session
from shadow_journal import exclusive_lock


def paper():
    return {"research_scan":{"action":"FLAT","status":"ALREADY_RECORDED"},
            "historical_candles_processed_this_run":0,
            "ledger":{"simulator":{"equity_usd":"10000","has_position":False}},
            "new_fill_events":[]}


def funding():
    return {"event":{"status":"ALREADY_RECORDED","observation":{
        "funding_time_utc":"2026-12-31T18:00:00+00:00"}},
        "history":{"observed_final_hours":1,
                   "unobserved_hourly_intervals_between_records":0}}


class CombinedResearchSessionTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        root=Path(self.tmp.name)
        self.heartbeat=root/"paper_heartbeat.json"
        self.funding=root/"funding.json"
        self.messages=[]

    def tearDown(self):
        self.tmp.cleanup()

    def emit(self,line,*,flush):
        self.assertTrue(flush)
        self.messages.append(json.loads(line))

    def start(self,**kwargs):
        return run_research_session(Mock(),heartbeat_path=self.heartbeat,
                                    funding_path=self.funding,
                                    emit=self.emit,**kwargs)

    def test_three_cycles_one_combined_status_each(self):
        with patch("run_research_session.synchronize_once",return_value=paper()) as p:
            with patch("run_research_session.collect_latest",return_value=funding()) as f:
                sleeps=[]
                result=self.start(max_cycles=3,interval_seconds=60,
                                  sleep=lambda s:sleeps.append(s))
        self.assertEqual(p.call_count,3)
        self.assertEqual(f.call_count,3)
        self.assertEqual(sleeps,[60,60])
        self.assertEqual(len(result),3)
        self.assertEqual([r["scan"] for r in result],[1,2,3])
        self.assertEqual(result[0]["unique_observed_final_hours"],1)
        self.assertEqual(inspect_heartbeat(self.heartbeat)["status"],"STOPPED")
        self.assertEqual(inspect_heartbeat(self.heartbeat)["successful_cycles"],3)

    def test_funding_failure_halts_after_paper_commit(self):
        with patch("run_research_session.synchronize_once",return_value=paper()) as p:
            with patch("run_research_session.collect_latest",side_effect=ValueError("funding journal")):
                with self.assertRaisesRegex(ValueError,"funding journal"):
                    self.start(max_cycles=2,interval_seconds=60)
        self.assertEqual(p.call_count,1)
        self.assertEqual(self.messages,[])
        self.assertEqual(inspect_heartbeat(self.heartbeat)["status"],"HALTED")
        self.assertEqual(inspect_heartbeat(self.heartbeat)["successful_cycles"],0)

    def test_paper_failure_skips_funding_and_halts(self):
        with patch("run_research_session.synchronize_once",side_effect=ValueError("missing candle")):
            with patch("run_research_session.collect_latest") as funding_read:
                with self.assertRaises(ValueError):
                    self.start(max_cycles=1)
        funding_read.assert_not_called()
        self.assertEqual(inspect_heartbeat(self.heartbeat)["status"],"HALTED")

    def test_conflicting_paper_runner_lock_prevents_any_work(self):
        with exclusive_lock(self.heartbeat):
            with patch("run_research_session.synchronize_once") as p:
                with self.assertRaises(FileExistsError):
                    self.start(max_cycles=1)
                p.assert_not_called()

    def test_conflicting_funding_runner_lock_prevents_any_work(self):
        runner=self.funding.with_name(self.funding.name+".runner")
        with exclusive_lock(runner):
            with patch("run_research_session.synchronize_once") as p:
                with self.assertRaises(FileExistsError):
                    self.start(max_cycles=1)
                p.assert_not_called()
        self.assertFalse(self.heartbeat.with_suffix(".json.lock").exists())

    def test_interrupt_marks_stopped_without_next_cycle(self):
        with patch("run_research_session.synchronize_once",return_value=paper()):
            with patch("run_research_session.collect_latest",return_value=funding()):
                with self.assertRaises(KeyboardInterrupt):
                    self.start(max_cycles=2,interval_seconds=60,
                               sleep=lambda _: (_ for _ in ()).throw(KeyboardInterrupt()))
        self.assertEqual(inspect_heartbeat(self.heartbeat)["status"],"STOPPED")
        self.assertEqual(inspect_heartbeat(self.heartbeat)["successful_cycles"],1)

    def test_invalid_input_rejected_before_connecting(self):
        for values in ({"interval_seconds":59},{"interval_seconds":True},
                       {"max_cycles":0},{"max_cycles":True},
                       {"days":0},{"days":8}):
            with self.subTest(values=values),self.assertRaises(ValueError):
                self.start(**values)
        self.assertFalse(self.heartbeat.exists())

    def test_archive_records_only_after_successful_paper_and_funding(self):
        with patch("run_research_session.synchronize_once",return_value={
            **paper(),"market_history_checkpoint":"runtime/test_market.json"
        }), patch("run_research_session.collect_latest",return_value=funding()), \
             patch("run_research_session.load_history",return_value={"schema":1}) as load, \
             patch("run_research_session.ingest_market_checkpoint",return_value={
                 "new_candles":{"15m":1},
                 "timeframe_coverage":{"15m":{"saved_candles":4}},
                 "historical_missing_15m_candles_between_saved_records":0
             }) as archive:
            result=self.start(max_cycles=1,archive_path=Path(self.tmp.name)/"archive.sqlite")
        self.assertEqual(result[0]["new_archived_15m_candles"],1)
        self.assertEqual(result[0]["archive_total_15m_candles"],4)
        load.assert_called_once()
        archive.assert_called_once()
        self.assertEqual(inspect_heartbeat(self.heartbeat)["status"],"STOPPED")

    def test_archive_failure_halts_research_without_claiming_complete_cycle(self):
        with patch("run_research_session.synchronize_once",return_value={
            **paper(),"market_history_checkpoint":"runtime/test_market.json"
        }), patch("run_research_session.collect_latest",return_value=funding()), \
             patch("run_research_session.load_history",return_value={"schema":1}), \
             patch("run_research_session.ingest_market_checkpoint",
                   side_effect=ValueError("conflicting candle")):
            with self.assertRaisesRegex(ValueError,"conflicting candle"):
                self.start(max_cycles=2,archive_path=Path(self.tmp.name)/"archive.sqlite")
        self.assertEqual(self.messages,[])
        self.assertEqual(inspect_heartbeat(self.heartbeat)["status"],"HALTED")

    def test_runner_has_no_trading_adapter(self):
        import run_research_session
        self.assertFalse(hasattr(run_research_session,"create_order"))
        self.assertFalse(hasattr(run_research_session,"RESTClient"))


if __name__=="__main__":
    unittest.main()
