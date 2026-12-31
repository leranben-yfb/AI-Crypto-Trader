import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

from crypto_market import Bar
from paper_simulator import PaperOrder
from persistent_paper import PaperLedger


def bar(ts, o=100, h=105, l=95, c=101):
    return Bar(ts, Decimal(str(o)), Decimal(str(h)), Decimal(str(l)),
               Decimal(str(c)), Decimal("100"))


class DurablePaperTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.path = Path(self.directory.name) / "paper.sqlite"

    def tearDown(self):
        self.directory.cleanup()

    def test_account_survives_restart(self):
        with PaperLedger(self.path, fee_rate="0", slippage_bps="0") as paper:
            queued = paper.enqueue_observed(
                PaperOrder("LONG", 1, Decimal("90"), Decimal("110")),
                signal_close=900, observed_ts=960, signal_id="signal-1")
            self.assertEqual(queued["eligible_bar_start"], 1800)
            paper.advance(bar(900))
            self.assertTrue(paper.snapshot()["simulator"]["pending"])
            self.assertFalse(paper.snapshot()["simulator"]["has_position"])
        with PaperLedger(self.path, fee_rate="0", slippage_bps="0") as paper:
            paper.advance(bar(1800))
            self.assertTrue(paper.snapshot()["simulator"]["has_position"])
            paper.advance(bar(2700, o=108, h=109, l=106, c=108))
            self.assertEqual(paper.snapshot()["simulator"]["closed_trades"], 0)
            # Target must be reachable within the bar (110).
            self.assertEqual(len([e for e in paper.events() if e["kind"] == "ENTRY"]), 1)
        with PaperLedger(self.path, fee_rate="0", slippage_bps="0") as paper:
            self.assertEqual(Decimal(paper.snapshot()["simulator"]["cash_usd"]), Decimal("10000"))
            self.assertEqual(paper.snapshot()["last_bar_start"], 2700)

    def test_duplicate_bar_is_idempotent(self):
        with PaperLedger(self.path) as paper:
            self.assertEqual(paper.advance(bar(0))["status"], "PROCESSED")
            self.assertEqual(paper.advance(bar(0))["status"], "ALREADY_PROCESSED")
            self.assertEqual(len(paper.events()), 0)

    def test_gap_fails_without_mutating_watermark(self):
        with PaperLedger(self.path) as paper:
            paper.advance(bar(0))
            with self.assertRaises(ValueError):
                paper.advance(bar(1800))
            self.assertEqual(paper.snapshot()["last_bar_start"], 0)

    def test_duplicate_intent_id_is_idempotent_after_restart(self):
        order = PaperOrder("LONG", 1, Decimal("90"), Decimal("110"))
        with PaperLedger(self.path) as paper:
            first = paper.enqueue_observed(
                order, signal_close=900, observed_ts=950, signal_id="same")
            self.assertEqual(first["status"], "QUEUED")
        with PaperLedger(self.path) as paper:
            again = paper.enqueue_observed(
                order, signal_close=900, observed_ts=950, signal_id="same")
            self.assertEqual(again["status"], "ALREADY_QUEUED")
            self.assertEqual(len([e for e in paper.events() if e["kind"] == "INTENT"]), 1)

    def test_conflicting_duplicate_signal_id_is_rejected(self):
        with PaperLedger(self.path) as paper:
            paper.enqueue_observed(PaperOrder("LONG", 1, Decimal("90"), Decimal("110")),
                                   signal_close=900, observed_ts=950, signal_id="same")
        with PaperLedger(self.path) as paper:
            with self.assertRaisesRegex(ValueError, "Conflicting details"):
                paper.enqueue_observed(PaperOrder("SHORT", 1, Decimal("110"), Decimal("90")),
                                       signal_close=900, observed_ts=950, signal_id="same")
            self.assertEqual(len([e for e in paper.events() if e["kind"] == "INTENT"]), 1)

    def test_observation_late_cannot_queue(self):
        with PaperLedger(self.path) as paper:
            with self.assertRaises(ValueError):
                paper.enqueue_observed(
                    PaperOrder("LONG", 1, Decimal("90"), Decimal("110")),
                    signal_close=900, observed_ts=1801, signal_id="late")
            self.assertEqual(len(paper.events()), 0)

    def test_fee_model_change_requires_separate_database(self):
        with PaperLedger(self.path, fee_rate="0.001"):
            pass
        with self.assertRaises(ValueError):
            PaperLedger(self.path, fee_rate="0.002")

    def test_invalid_ohlc_rolls_back(self):
        with PaperLedger(self.path) as paper:
            with self.assertRaises(ValueError):
                paper.advance(bar(0, o=100, h=90, l=80, c=100))
            self.assertIsNone(paper.snapshot()["last_bar_start"])

    def test_cannot_queue_a_second_position(self):
        with PaperLedger(self.path) as paper:
            paper.enqueue_observed(
                PaperOrder("LONG", 1, Decimal("90"), Decimal("110")),
                signal_close=900, observed_ts=950, signal_id="a")
            with self.assertRaises(ValueError):
                paper.enqueue_observed(
                    PaperOrder("LONG", 1, Decimal("90"), Decimal("110")),
                    signal_close=900, observed_ts=951, signal_id="b")

    def test_stress_stop_persists_across_restart(self):
        with PaperLedger(self.path, fee_rate="0", slippage_bps="0") as paper:
            paper.enqueue_observed(PaperOrder("LONG", 1, Decimal("90"), Decimal("110")),
                                   signal_close=900, observed_ts=901, signal_id="one")
            paper.advance(bar(900, o=100, h=101, l=99, c=100))
            paper.advance(bar(1800, o=100, h=101, l=96, c=99))
        with PaperLedger(self.path, fee_rate="0", slippage_bps="0") as paper:
            result = paper.advance(bar(2700, o=95, h=97, l=85, c=92))
            self.assertEqual(result["events"][0]["type"], "EXIT")
            self.assertEqual(result["events"][0]["reason"], "STOP")
            self.assertFalse(paper.snapshot()["simulator"]["has_position"])
            self.assertEqual(Decimal(paper.snapshot()["simulator"]["realized_pnl_usd"]), Decimal("-0.10"))
            self.assertEqual(paper.snapshot()["simulator"]["closed_trades"], 1)
        with PaperLedger(self.path, fee_rate="0", slippage_bps="0") as paper:
            self.assertEqual(paper.snapshot()["simulator"]["closed_trades"], 1)
            self.assertEqual(Decimal(paper.snapshot()["simulator"]["realized_pnl_usd"]), Decimal("-0.10"))


if __name__ == "__main__":
    unittest.main()
