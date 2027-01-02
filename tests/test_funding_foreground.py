"""Supervised final funding monitor must be bounded and fail closed."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from run_funding_foreground import run_funding_foreground
from shadow_journal import exclusive_lock


def outcome(status="ALREADY_RECORDED", hours=1, missing=0, new_missing=0):
    return {
        "event": {
            "status": status,
            "observation": {"funding_time_utc": "2026-12-31T18:00:00+00:00",
                            "final_rate_fraction": "0.000018"},
            "missing_hourly_intervals_since_previous": new_missing
        },
        "history": {"observed_final_hours": hours,
                    "unobserved_hourly_intervals_between_records": missing}
    }


class FundingForegroundTests(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.path = Path(self.t.name) / "funding.json"
        self.output = []

    def tearDown(self):
        self.t.cleanup()

    def emit(self, line, *, flush):
        self.assertTrue(flush)
        self.output.append(json.loads(line))

    def test_three_scans_first_new_then_duplicate(self):
        client = Mock()
        with patch("run_funding_foreground.collect_latest",
                   side_effect=[outcome("RECORDED"), outcome(), outcome()]) as getter:
            pauses = []
            result = run_funding_foreground(client, journal=self.path,
                max_cycles=3, interval_seconds=60, emit=self.emit,
                sleep=lambda seconds: pauses.append(seconds))
        self.assertEqual(getter.call_count, 3)
        self.assertEqual(pauses, [60, 60])
        self.assertEqual([x["status"] for x in result],
                         ["RECORDED", "ALREADY_RECORDED", "ALREADY_RECORDED"])
        self.assertEqual(len(self.output), 3)
        self.assertEqual(result[-1]["unique_final_hours"], 1)

    def test_error_halts_without_hidden_retry(self):
        client = Mock()
        with patch("run_funding_foreground.collect_latest",
                   side_effect=[outcome(), ValueError("source conflict"), outcome()]) as getter:
            pauses = []
            with self.assertRaisesRegex(ValueError, "source conflict"):
                run_funding_foreground(client, journal=self.path, max_cycles=3,
                    interval_seconds=60, emit=self.emit,
                    sleep=lambda seconds: pauses.append(seconds))
        self.assertEqual(getter.call_count, 2)
        self.assertEqual(pauses, [60])
        self.assertEqual(len(self.output), 1)

    def test_parallel_foreground_lock_fails_closed(self):
        lock_path = self.path.with_name(self.path.name + ".runner")
        with exclusive_lock(lock_path):
            with self.assertRaises(FileExistsError):
                run_funding_foreground(Mock(), journal=self.path,
                    interval_seconds=60, max_cycles=1, emit=self.emit)
        self.assertEqual(self.output, [])

    def test_invalid_interval_or_max_cycles(self):
        for i in (0, 59, 3601, True):
            with self.subTest(interval=i), self.assertRaises(ValueError):
                run_funding_foreground(Mock(), journal=self.path,
                    interval_seconds=i, max_cycles=1, emit=self.emit)
        for n in (0, -1, True):
            with self.subTest(max_cycles=n), self.assertRaises(ValueError):
                run_funding_foreground(Mock(), journal=self.path,
                    max_cycles=n, emit=self.emit)

    def test_interrupt_propagates_and_releases_lock(self):
        with patch("run_funding_foreground.collect_latest", return_value=outcome()):
            with self.assertRaises(KeyboardInterrupt):
                run_funding_foreground(Mock(), journal=self.path,
                    max_cycles=2, interval_seconds=60,
                    sleep=lambda _: (_ for _ in ()).throw(KeyboardInterrupt()),
                    emit=self.emit)
        self.assertFalse(self.path.with_name(self.path.name + ".runner.lock").exists())

    def test_gap_count_is_reported_without_fake_rate_rows(self):
        with patch("run_funding_foreground.collect_latest",
                   return_value=outcome("RECORDED", hours=2, missing=3, new_missing=3)):
            records = run_funding_foreground(Mock(), journal=self.path,
                max_cycles=1, interval_seconds=60, emit=self.emit)
        self.assertEqual(records[0]["newly_identified_missing_hours"], 3)
        self.assertEqual(records[0]["unique_final_hours"], 2)

    def test_no_order_function_on_service(self):
        import run_funding_foreground
        self.assertFalse(hasattr(run_funding_foreground, "place_order"))
        self.assertFalse(hasattr(run_funding_foreground, "RESTClient"))


if __name__ == "__main__":
    unittest.main()
