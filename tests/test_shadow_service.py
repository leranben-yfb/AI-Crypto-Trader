import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from run_shadow_service import run_foreground


class ShadowServiceTests(unittest.TestCase):
    def test_one_cycle_invokes_read_only_scan_once(self):
        result = {"status": "RECORDED", "entry": {
            "bar_close_utc": "2026-12-31T16:45:00+00:00", "action": "FLAT"
        }}
        with tempfile.TemporaryDirectory() as t, patch("run_shadow_service.poll_once", return_value=result) as func:
            run_foreground(Mock(), Path(t) / "journal.json", max_cycles=1)
            func.assert_called_once()

    def test_bounded_monitor_runs_fixed_number_of_scans(self):
        result = {"status": "ALREADY_RECORDED", "entry": {
            "bar_close_utc": "2026-12-31T16:45:00+00:00", "action": "FLAT"
        }}
        with patch("run_shadow_service.poll_once", return_value=result) as scan, \
                patch("run_shadow_service.time.sleep") as sleep:
            run_foreground(Mock(), Path("unused"), interval_seconds=30, max_cycles=3)
        self.assertEqual(scan.call_count, 3)
        self.assertEqual(sleep.call_count, 2)

    def test_rejects_bad_polling_interval(self):
        with self.assertRaises(ValueError):
            run_foreground(Mock(), Path("x"), interval_seconds=2, max_cycles=1)

    def test_failed_scan_does_not_raise_or_persist(self):
        with tempfile.TemporaryDirectory() as t:
            path = Path(t) / "journal.json"
            with patch("run_shadow_service.poll_once", side_effect=ValueError("stale")):
                run_foreground(Mock(), path, max_cycles=1)
            self.assertFalse(path.exists())

    def test_existing_lock_halts_loop(self):
        with patch("run_shadow_service.poll_once", side_effect=FileExistsError):
            with self.assertRaises(RuntimeError):
                run_foreground(Mock(), Path("unused"), max_cycles=1)


if __name__ == "__main__":
    unittest.main()
