"""Officially dated Dec 31 CDE market break is NOT a missing tradable bar."""
import json
import tempfile
import unittest
from datetime import datetime,timezone
from decimal import Decimal
from pathlib import Path
from unittest.mock import Mock,patch

from crypto_market import Bar
from persistent_paper import PaperLedger
from paper_heartbeat import inspect_heartbeat
from venue_calendar import (confirmed_gap_periods,confirms_entire_missing_span,
                            is_confirmed_closed_at,is_confirmed_closed_candle_start)

START=int(datetime(2026,12,31,21,45,tzinfo=timezone.utc).timestamp())
REOPEN=int(datetime(2026,12,31,23,0,tzinfo=timezone.utc).timestamp())

def bar(ts):
    return Bar(ts,Decimal("50000"),Decimal("50100"),Decimal("49900"),
               Decimal("50025"),Decimal("100"))

class VenueMaintenanceTests(unittest.TestCase):
    def test_official_holiday_shift_precise_utc_interval(self):
        self.assertFalse(is_confirmed_closed_at(datetime(2026,12,31,21,59,tzinfo=timezone.utc)))
        self.assertTrue(is_confirmed_closed_at(datetime(2026,12,31,22,30,tzinfo=timezone.utc)))
        self.assertFalse(is_confirmed_closed_at(datetime(2026,12,31,23,0,tzinfo=timezone.utc)))
        with self.assertRaises(ValueError):
            is_confirmed_closed_at(datetime(2026,12,31,22,30))

    def test_only_exact_missing_closure_bars_are_allowed(self):
        self.assertTrue(confirms_entire_missing_span(START,REOPEN))
        self.assertEqual(confirmed_gap_periods(START,REOPEN),4)
        self.assertFalse(confirms_entire_missing_span(START,REOPEN+900))
        self.assertFalse(confirms_entire_missing_span(START-900,REOPEN))
        self.assertFalse(confirms_entire_missing_span(START,START+900))
        self.assertFalse(is_confirmed_closed_candle_start(START))

    def test_flat_paper_state_can_cross_closed_interval_without_fake_fill(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"paper.sqlite"
            with PaperLedger(path) as paper:
                paper.advance(bar(START))
                before=paper.snapshot()["simulator"]
                skipped=paper.advance_over_confirmed_venue_closure(bar(REOPEN))
                self.assertEqual(skipped["confirmed_nontradable_candles_skipped"],4)
                after=paper.snapshot()["simulator"]
                self.assertEqual(after["cash_usd"],before["cash_usd"])
                self.assertEqual(after["equity_usd"],before["equity_usd"])
                self.assertFalse(after["has_position"])
                self.assertEqual(len(paper.events()),1)
                self.assertEqual(paper.events()[0]["kind"],"VENUE_CLOSED")
                self.assertEqual(paper.snapshot()["last_bar_start"],REOPEN)
                self.assertEqual(skipped["status"],"PROCESSED")
                self.assertEqual(skipped["events"],[])

    def test_pending_exposure_blocks_closure_skip_without_mutation(self):
        from paper_simulator import PaperOrder
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"paper.sqlite"
            with PaperLedger(path) as paper:
                paper.advance(bar(START))
                paper.enqueue_observed(PaperOrder("LONG",1,Decimal("49000"),Decimal("52000")),
                    signal_close=START+900,observed_ts=START+901,signal_id="maintenance-test")
                old=paper.snapshot()
                with self.assertRaisesRegex(ValueError,"Exposure exists"):
                    paper.advance_over_confirmed_venue_closure(bar(REOPEN))
                self.assertEqual(paper.snapshot(),old)
                self.assertEqual([e["kind"] for e in paper.events()],["INTENT"])

    def test_unexpected_candle_gap_cannot_be_skipped(self):
        with tempfile.TemporaryDirectory() as tmp:
            with PaperLedger(Path(tmp)/"paper.sqlite") as paper:
                paper.advance(bar(START))
                with self.assertRaises(ValueError):
                    paper.advance_over_confirmed_venue_closure(bar(REOPEN+900))
                self.assertEqual(paper.snapshot()["last_bar_start"],START)

    def test_combined_monitor_maintains_heartbeat_without_network_at_maintenance(self):
        from run_research_session import run_research_session
        with tempfile.TemporaryDirectory() as tmp:
            heartbeat=Path(tmp)/"heartbeat.json"
            captured=[]
            with patch("run_research_session.synchronize_once") as paper, \
                 patch("run_research_session.collect_latest") as funding:
                result=run_research_session(Mock(),max_cycles=1,
                    clock=lambda:datetime(2026,12,31,22,30,tzinfo=timezone.utc),
                    heartbeat_path=heartbeat,funding_path=Path(tmp)/"fund.json",
                    emit=lambda line,**kw:captured.append(json.loads(line)))
            paper.assert_not_called()
            funding.assert_not_called()
            self.assertEqual(result[0]["paper_signal_status"],"NOT_EVALUATED_MARKET_CLOSED")
            self.assertIsNone(result[0]["paper_signal"])
            self.assertFalse(result[0]["trade_authorized"])
            self.assertEqual(inspect_heartbeat(heartbeat)["status"],"STOPPED")
            self.assertEqual(captured,result)

if __name__=="__main__":
    unittest.main()
