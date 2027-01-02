"""No guessed BTC trades/fills while crossing verified venue holiday closure."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from durable_paper_bridge import update_paper_ledger
from forward_paper_audit import audit_forward_paper
from forward_trade_source_eras import audit_forward_trade_source_eras
from persistent_paper import PaperLedger
from datetime import datetime, timezone
from decimal import Decimal
from crypto_market import Bar

START=int(datetime(2026,12,31,21,45,tzinfo=timezone.utc).timestamp())
REOPEN=int(datetime(2026,12,31,23,0,tzinfo=timezone.utc).timestamp())

def bar(ts):
    return Bar(ts,Decimal("50000"),Decimal("50100"),Decimal("49900"),
               Decimal("50025"),Decimal("100"))


class MaintenancePaperBridgeTests(unittest.TestCase):
    def test_replays_real_bars_across_verified_closure_only_when_flat(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"paper.sqlite"
            shadow=Path(tmp)/"shadow.json"
            with PaperLedger(path) as paper, \
                 patch("durable_paper_bridge.decode",
                       return_value={"15m":[bar(START),bar(REOPEN)]}), \
                 patch("durable_paper_bridge.observed_signals",return_value=([],0)):
                r=update_paper_ledger({},{"schema":1,"entries":[]},paper)
                self.assertEqual(r["historical_candles_processed_this_run"],2)
                self.assertEqual(r["confirmed_nontradable_15m_candles_skipped"],4)
                self.assertEqual([e["kind"] for e in paper.events()],["VENUE_CLOSED"])
                self.assertEqual(r["ledger"]["last_bar_start"],REOPEN)
            report=audit_forward_paper(path)
            self.assertEqual(report["closed_trades"],0)
            self.assertEqual(report["event_counts"]["VENUE_CLOSED"],1)
            eras=audit_forward_trade_source_eras(path,shadow)
            self.assertEqual(eras["total_completed_paper_trades"],0)

    def test_restart_after_maintenance_does_not_skip_again(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"paper.sqlite"
            with PaperLedger(path) as p:
                p.advance(bar(START))
            with PaperLedger(path) as p, \
                 patch("durable_paper_bridge.decode",
                       return_value={"15m":[bar(START),bar(REOPEN)]}), \
                 patch("durable_paper_bridge.observed_signals",return_value=([],0)):
                result=update_paper_ledger({},{"schema":1,"entries":[]},p)
                self.assertEqual(result["historical_candles_processed_this_run"],1)
                self.assertEqual(result["confirmed_nontradable_15m_candles_skipped"],4)
            with PaperLedger(path) as p, \
                 patch("durable_paper_bridge.decode",
                       return_value={"15m":[bar(START),bar(REOPEN)]}), \
                 patch("durable_paper_bridge.observed_signals",return_value=([],0)):
                r=update_paper_ledger({},{"schema":1,"entries":[]},p)
                self.assertEqual(r["historical_candles_processed_this_run"],0)
                self.assertEqual(r["confirmed_nontradable_15m_candles_skipped"],0)
                self.assertEqual(len(p.events()),1)

    def test_unscheduled_gap_never_advanced(self):
        with tempfile.TemporaryDirectory() as tmp:
            with PaperLedger(Path(tmp)/"paper.sqlite") as p:
                p.advance(bar(START))
                original=p.snapshot()
                with patch("durable_paper_bridge.decode",
                           return_value={"15m":[bar(START),bar(REOPEN+900)]}), \
                     patch("durable_paper_bridge.observed_signals",return_value=([],0)):
                    with self.assertRaisesRegex(ValueError,"catch-up gap"):
                        update_paper_ledger({},{"schema":1,"entries":[]},p)
                self.assertEqual(p.snapshot(),original)

if __name__=="__main__":
    unittest.main()
