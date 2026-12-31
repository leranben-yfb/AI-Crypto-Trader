"""Offline integration of verified observation times, candles and SQLite."""
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from crypto_market import BAR_SECONDS
from durable_paper_bridge import update_paper_ledger
from persistent_paper import PaperLedger


END = 200 * 86400
STEP = 900


def utc(ts):
    return datetime.fromtimestamp(ts, timezone.utc).isoformat()


def history(count=15):
    frames = {}
    for tf, sec in BAR_SECONDS.items():
        bars = []
        for n in range(count, 0, -1):
            ts = END - n * sec
            bars.append({
                "start": str(ts), "open": "50000", "high": "50050",
                "low": "49950", "close": "50010", "volume": "100"
            })
        frames[tf] = bars
    return {"schema": 1, "product_id": "BIP-20DEC30-CDE",
            "as_of_utc": utc(END), "research_days": 1,
            "timeframes": frames}


def signal(close, *, action="WATCH_LONG", observed=None, setup=True):
    row = {"bar_close_unix": close, "bar_close_utc": utc(close),
           "model": "TEST_FIXED", "research_only": True,
           "action": action, "reasons": []}
    if observed is not None:
        row["observed_utc"] = utc(observed)
    if setup:
        row["hypothetical_setup"] = {
            "reference_price": "50000", "hypothetical_stop": "49000",
            "hypothetical_target": "51000"
        }
    return row


def journal(rows):
    return {"schema": 1, "entries": rows}


class DurablePaperBridgeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = Path(self.tmp.name) / "paper.sqlite"

    def tearDown(self):
        self.tmp.cleanup()

    def test_observed_signal_persists_position_across_restart(self):
        close = END - 8 * STEP
        log = journal([signal(close, observed=close + 60)])
        with PaperLedger(self.db) as paper:
            result = update_paper_ledger(history(), log, paper)
            self.assertEqual(result["observed_signal_handling"]["queued"], 1)
            self.assertTrue(result["ledger"]["simulator"]["has_position"])
            self.assertEqual(len([e for e in paper.events() if e["kind"] == "ENTRY"]), 1)
        with PaperLedger(self.db) as paper:
            repeat = update_paper_ledger(history(), log, paper)
            self.assertEqual(repeat["historical_candles_processed_this_run"], 0)
            self.assertEqual(len([e for e in paper.events() if e["kind"] == "ENTRY"]), 1)
            self.assertTrue(paper.snapshot()["simulator"]["has_position"])

    def test_entry_never_occurs_before_actual_observation(self):
        close = END - 8 * STEP
        log = journal([signal(close, observed=close + 60)])
        with PaperLedger(self.db) as paper:
            update_paper_ledger(history(), log, paper)
            events = [e for e in paper.events() if e["kind"] == "ENTRY"]
            self.assertEqual(events[0]["bar_start"], close + STEP)

    def test_flat_and_legacy_do_not_open_positions(self):
        c1 = END - 10 * STEP
        c2 = END - 8 * STEP
        log = journal([signal(c1, action="FLAT", observed=None, setup=False),
                       signal(c2, action="FLAT", observed=c2 + 60, setup=False)])
        with PaperLedger(self.db) as paper:
            result = update_paper_ledger(history(), log, paper)
            self.assertFalse(paper.snapshot()["simulator"]["has_position"])
            self.assertEqual(result["observed_signal_handling"]["legacy_without_observation_time"], 1)
            self.assertEqual(result["observed_signal_handling"]["flat"], 1)

    def test_candle_gap_rejected_without_mutation(self):
        log = journal([])
        damaged = history()
        del damaged["timeframes"]["15m"][4]
        with PaperLedger(self.db) as paper:
            with self.assertRaisesRegex(ValueError, "candle gap"):
                update_paper_ledger(damaged, log, paper)
            self.assertIsNone(paper.snapshot()["last_bar_start"])

    def test_recovery_requires_next_missing_candle(self):
        log = journal([])
        with PaperLedger(self.db) as paper:
            update_paper_ledger(history(), log, paper)
            # A subsequent collection starts after 2 missing candle opens.
            later = history()
            for row in later["timeframes"]["15m"]:
                row["start"] = str(int(row["start"]) + 20 * STEP)
            later["as_of_utc"] = utc(END + 20 * STEP)
            with self.assertRaisesRegex(ValueError, "catch-up gap"):
                update_paper_ledger(later, log, paper)
            self.assertEqual(paper.snapshot()["last_bar_start"], END - STEP)

    def test_old_gap_before_watermark_does_not_block_safe_catchup(self):
        with PaperLedger(self.db) as paper:
            update_paper_ledger(history(), journal([]), paper)
            later = history()
            for row in later["timeframes"]["15m"]:
                row["start"] = str(int(row["start"]) + STEP)
            later["as_of_utc"] = utc(END + STEP)
            del later["timeframes"]["15m"][2]  # gap well before persisted watermark
            result = update_paper_ledger(later, journal([]), paper)
            self.assertEqual(result["historical_candles_processed_this_run"], 1)
            self.assertEqual(paper.snapshot()["last_bar_start"], END)

    def test_new_gap_fails_before_advancing_any_candles(self):
        with PaperLedger(self.db) as paper:
            update_paper_ledger(history(), journal([]), paper)
            later = history()
            for row in later["timeframes"]["15m"]:
                row["start"] = str(int(row["start"]) + 3 * STEP)
            later["as_of_utc"] = utc(END + 3 * STEP)
            del later["timeframes"]["15m"][-2]
            with self.assertRaisesRegex(ValueError, "candle gap"):
                update_paper_ledger(later, journal([]), paper)
            self.assertEqual(paper.snapshot()["last_bar_start"], END - STEP)

    def test_stale_history_before_watermark_rejected(self):
        with PaperLedger(self.db) as paper:
            update_paper_ledger(history(), journal([]), paper)
            stale = history()
            for row in stale["timeframes"]["15m"]:
                row["start"] = str(int(row["start"]) - 20 * STEP)
            stale["as_of_utc"] = utc(END - 20 * STEP)
            with self.assertRaisesRegex(ValueError, "older than durable"):
                update_paper_ledger(stale, journal([]), paper)
            self.assertEqual(paper.snapshot()["last_bar_start"], END - STEP)

    def test_no_exchange_imports(self):
        import durable_paper_bridge
        import run_persistent_paper
        self.assertFalse(hasattr(durable_paper_bridge, "RESTClient"))
        self.assertFalse(hasattr(run_persistent_paper, "RESTClient"))


if __name__ == "__main__":
    unittest.main()
