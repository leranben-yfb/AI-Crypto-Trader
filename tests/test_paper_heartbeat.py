import tempfile
import unittest
from datetime import datetime, timezone, timedelta
from pathlib import Path
from unittest.mock import Mock, patch

from paper_heartbeat import write_heartbeat, inspect_heartbeat
from run_paper_foreground import run_paper_foreground


def utc(ts):
    return datetime.fromtimestamp(ts, timezone.utc)


def response():
    return {
        "research_scan": {"action": "FLAT", "status": "ALREADY_RECORDED"},
        "historical_candles_processed_this_run": 0,
        "ledger": {"simulator": {"equity_usd": "10000", "has_position": False,
                                 "closed_trades": 0}},
        "new_fill_events": []
    }


class HeartbeatTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "heartbeat.json"

    def tearDown(self):
        self.tmp.cleanup()

    def test_uninitialized_heartbeat_does_not_claim_running(self):
        self.assertEqual(inspect_heartbeat(self.path)["status"], "NOT_RECORDED")

    def test_stopped_and_stale_distinguishable(self):
        write_heartbeat(self.path, state="RUNNING", cycles=2, at=utc(1000))
        self.assertEqual(inspect_heartbeat(self.path, now=utc(1050))["status"],
                         "RECENT_HEARTBEAT_UNVERIFIED")
        self.assertEqual(inspect_heartbeat(self.path, now=utc(1300))["status"],
                         "RECENT_HEARTBEAT_UNVERIFIED")
        self.assertEqual(inspect_heartbeat(self.path, now=utc(1719))["status"],
                         "RECENT_HEARTBEAT_UNVERIFIED")
        self.assertEqual(inspect_heartbeat(self.path, now=utc(1721))["status"],
                         "STALE_HEARTBEAT")
        self.assertEqual(inspect_heartbeat(self.path, now=utc(1300))["stale_after_seconds"],720)
        write_heartbeat(self.path, state="STOPPED", cycles=2, at=utc(1300))
        self.assertEqual(inspect_heartbeat(self.path, now=utc(2000))["status"], "STOPPED")

    def test_bounded_run_marks_stopped(self):
        with patch("run_paper_foreground.synchronize_once", return_value=response()):
            run_paper_foreground(Mock(), max_cycles=2, interval_seconds=30,
                                 sleep=lambda _: None, emit=lambda *a, **k: None,
                                 heartbeat_path=self.path)
        self.assertEqual(inspect_heartbeat(self.path)["status"], "STOPPED")
        self.assertEqual(inspect_heartbeat(self.path)["successful_cycles"], 2)
        self.assertFalse(self.path.with_suffix(".json.lock").exists())

    def test_exception_marks_halted(self):
        with patch("run_paper_foreground.synchronize_once", side_effect=ValueError("gap")):
            with self.assertRaisesRegex(ValueError, "gap"):
                run_paper_foreground(Mock(), max_cycles=2,
                                     heartbeat_path=self.path,
                                     emit=lambda *a, **k: None)
        self.assertEqual(inspect_heartbeat(self.path)["status"], "HALTED")

    def test_duplicate_monitor_lock_blocks_start(self):
        from shadow_journal import exclusive_lock
        with exclusive_lock(self.path):
            with self.assertRaises(FileExistsError):
                run_paper_foreground(Mock(), max_cycles=1, heartbeat_path=self.path,
                                     emit=lambda *a, **k: None)

    def test_clean_keyboard_interrupt_marks_stopped(self):
        with patch("run_paper_foreground.synchronize_once", return_value=response()):
            with self.assertRaises(KeyboardInterrupt):
                run_paper_foreground(Mock(), max_cycles=2, heartbeat_path=self.path,
                                     sleep=lambda _: (_ for _ in ()).throw(KeyboardInterrupt()),
                                     emit=lambda *a, **k: None)
        self.assertEqual(inspect_heartbeat(self.path)["status"], "STOPPED")


if __name__ == "__main__":
    unittest.main()
