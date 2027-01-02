import unittest
from decimal import Decimal
from crypto_market import Bar
from paper_simulator import PaperOrder, PaperSimulator

D = Decimal


def bar(start, opening, high, low, close):
    return Bar(start, D(str(opening)), D(str(high)), D(str(low)), D(str(close)), D("100"))


class PaperSimulatorTests(unittest.TestCase):
    def test_signal_only_fills_on_following_bar(self):
        sim = PaperSimulator(fee_rate="0", slippage_bps="0")
        sim.advance(bar(0, 100, 101, 99, 100))
        sim.enqueue(PaperOrder("LONG", 1, D("90"), D("120")))
        self.assertTrue(sim.summary()["pending"])
        self.assertEqual(sim.summary()["closed_trades"], 0)
        events = sim.advance(bar(900, 102, 108, 101, 105))
        self.assertEqual(events[0]["type"], "ENTRY")
        self.assertEqual(events[0]["price"], "102")
        self.assertTrue(sim.summary()["has_position"])

    def test_stop_priority_if_stop_and_target_both_hit(self):
        sim = PaperSimulator(fee_rate="0", slippage_bps="0")
        sim.enqueue(PaperOrder("LONG", 1, D("90"), D("110")))
        events = sim.advance(bar(0, 100, 120, 80, 105))
        self.assertEqual([e["type"] for e in events], ["ENTRY", "EXIT"])
        self.assertEqual(events[1]["reason"], "STOP")
        self.assertEqual(events[1]["price"], "90")
        self.assertEqual(sim.summary()["realized_pnl_usd"], "-0.10")

    def test_gapping_stop_uses_worse_open(self):
        sim = PaperSimulator(fee_rate="0", slippage_bps="0")
        sim.enqueue(PaperOrder("LONG", 1, D("90"), D("110")))
        sim.advance(bar(0, 100, 103, 96, 100))
        events = sim.advance(bar(900, 85, 91, 80, 88))
        self.assertEqual(events[0]["price"], "85")
        self.assertEqual(events[0]["reason"], "STOP")

    def test_short_target(self):
        sim = PaperSimulator(fee_rate="0", slippage_bps="0")
        sim.enqueue(PaperOrder("SHORT", 2, D("110"), D("90")))
        events = sim.advance(bar(0, 100, 105, 88, 92))
        self.assertEqual(events[1]["reason"], "TARGET")
        self.assertEqual(events[1]["price"], "90")
        self.assertEqual(sim.summary()["realized_pnl_usd"], "0.20")

    def test_fees_and_slippage_reduce_result(self):
        sim = PaperSimulator(fee_rate="0.001", slippage_bps="10")
        sim.enqueue(PaperOrder("LONG", 1, D("90"), D("110")))
        events = sim.advance(bar(0, 100, 111, 99, 110))
        self.assertEqual(events[1]["reason"], "TARGET")
        self.assertLess(sim.cash, D("10000.10"))

    def test_reject_duplicate_or_gapped_candles(self):
        sim = PaperSimulator()
        sim.advance(bar(0, 100, 101, 99, 100))
        with self.assertRaises(ValueError):
            sim.advance(bar(0, 100, 101, 99, 100))
        with self.assertRaises(ValueError):
            sim.advance(bar(1800, 100, 101, 99, 100))

    def test_reject_second_order_or_bad_direction(self):
        sim = PaperSimulator()
        with self.assertRaises(ValueError):
            sim.enqueue(PaperOrder("BUY", 1, D("90"), D("110")))
        sim.enqueue(PaperOrder("LONG", 1, D("90"), D("110")))
        with self.assertRaises(ValueError):
            sim.enqueue(PaperOrder("LONG", 1, D("90"), D("110")))

    def test_invalidated_at_next_open(self):
        sim = PaperSimulator(fee_rate="0", slippage_bps="0")
        sim.enqueue(PaperOrder("LONG", 1, D("90"), D("110")))
        events = sim.advance(bar(0, 112, 115, 111, 113))
        self.assertEqual(events[0]["type"], "SKIPPED")
        self.assertFalse(sim.summary()["has_position"])

    def test_equity_marks_unrealized(self):
        sim = PaperSimulator(fee_rate="0", slippage_bps="0")
        sim.enqueue(PaperOrder("LONG", 1, D("90"), D("120")))
        sim.advance(bar(0, 100, 110, 98, 108))
        self.assertEqual(sim.summary()["equity_usd"], "10000.08")


if __name__ == "__main__":
    unittest.main()
