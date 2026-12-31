"""Supervised read-only paper polling must be bounded and fail closed."""
import json
import unittest
from unittest.mock import Mock, patch

from run_paper_foreground import run_paper_foreground


def response(*, status="ALREADY_RECORDED", candles=0, position=False):
    return {
        "research_scan": {"action": "FLAT", "status": status},
        "historical_candles_processed_this_run": candles,
        "ledger": {"simulator": {
            "equity_usd": "10000", "has_position": position, "closed_trades": 0
        }},
        "new_fill_events": [],
    }


class ForegroundPaperTests(unittest.TestCase):
    def test_three_cycles_keep_existing_paper_state(self):
        messages = []
        calls = []
        def fake_emit(value, *, flush):
            self.assertTrue(flush)
            messages.append(json.loads(value))
        with patch("run_paper_foreground.synchronize_once",
                   side_effect=[response(candles=2), response(), response()]) as sync:
            out = run_paper_foreground(
                Mock(), max_cycles=3, interval_seconds=30,
                sync_kwargs={"paper_equity": "10000"},
                sleep=lambda seconds: calls.append(seconds), emit=fake_emit)
        self.assertEqual(len(out), 3)
        self.assertEqual(sync.call_count, 3)
        self.assertEqual(calls, [30, 30])
        self.assertEqual([m["new_completed_candles"] for m in messages], [2, 0, 0])
        self.assertEqual(out[-1]["hypothetical_equity_usd"], "10000")

    def test_failure_stops_without_polling_again(self):
        calls = []
        with patch("run_paper_foreground.synchronize_once",
                   side_effect=[response(), ValueError("missing candle"), response()]) as sync:
            with self.assertRaisesRegex(ValueError, "missing candle"):
                run_paper_foreground(Mock(), max_cycles=3, interval_seconds=60,
                                     sleep=lambda s: calls.append(s),
                                     emit=lambda text, **kw: None)
        self.assertEqual(sync.call_count, 2)
        self.assertEqual(calls, [60])

    def test_lock_conflict_stops_immediately(self):
        with patch("run_paper_foreground.synchronize_once", side_effect=FileExistsError):
            with self.assertRaises(FileExistsError):
                run_paper_foreground(Mock(), max_cycles=2,
                                     sleep=lambda _: None, emit=lambda *a, **k: None)

    def test_invalid_interval_and_max_cycles_rejected(self):
        for interval in (0, 29, 901):
            with self.assertRaises(ValueError):
                run_paper_foreground(Mock(), interval_seconds=interval,
                                     max_cycles=1, emit=lambda *a, **k: None)
        for cycles in (0, -2):
            with self.assertRaises(ValueError):
                run_paper_foreground(Mock(), max_cycles=cycles, emit=lambda *a, **k: None)

    def test_no_broker_order_adapter(self):
        import run_paper_foreground
        self.assertFalse(hasattr(run_paper_foreground, "create_order"))
        self.assertFalse(hasattr(run_paper_foreground, "submit_order"))


if __name__ == "__main__":
    unittest.main()
