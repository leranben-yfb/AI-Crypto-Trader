import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

from shadow_journal import exclusive_lock, load_journal, record_snapshot


def snapshot(close="2026-12-31T16:45:00+00:00", *, usable=True, action="FLAT"):
    return {
        "mode": "READ_ONLY_RESEARCH", "data_usable_for_research": usable,
        "timeframes": {"15m": {"quality": {"ok": usable,
                                              "last_close_utc": close}}}
    }


def decision(action="FLAT"):
    return {"model": "RESEARCH_0.1", "action": action, "reasons": ["Research only"],
            "trade_authorized": False}


class ShadowJournalTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "shadow.json"

    def tearDown(self):
        self.tmp.cleanup()

    def test_first_record_and_restart_deduplication(self):
        with patch("shadow_journal.evaluate", return_value=decision()):
            first = record_snapshot(self.path, snapshot())
            second = record_snapshot(self.path, snapshot())
        self.assertEqual(first["status"], "RECORDED")
        self.assertEqual(second["status"], "ALREADY_RECORDED")
        self.assertEqual(len(load_journal(self.path)["entries"]), 1)

    def test_fingerprint_is_frozen_for_running_process(self):
        import shadow_journal
        with patch("shadow_journal.research_source_fingerprint",
                   side_effect=AssertionError("Should not rehash files mid-session")):
            with patch("shadow_journal.evaluate", return_value=decision()):
                record = record_snapshot(self.path, snapshot())
        self.assertEqual(record["entry"]["research_source_sha256"],
                         shadow_journal.ACTIVE_RESEARCH_SOURCE_SHA256)

    def test_observation_records_source_code_fingerprint(self):
        with patch("shadow_journal.evaluate", return_value=decision()):
            output = record_snapshot(self.path, snapshot())
        fingerprint = output["entry"]["research_source_sha256"]
        self.assertEqual(len(fingerprint), 64)
        self.assertTrue(all(letter in "0123456789abcdef" for letter in fingerprint))

    def test_timeframe_trends_are_persisted_as_diagnostics_only(self):
        source = snapshot()
        for tf, trend in (("15m", "BEAR"), ("1h", "MIXED"),
                          ("4h", "BULL"), ("1d", "MIXED")):
            source["timeframes"].setdefault(tf, {})["metrics"] = {"trend": trend}
        with patch("shadow_journal.evaluate", return_value=decision()):
            result = record_snapshot(self.path, source)
        self.assertEqual(result["entry"]["observed_trends"],
                         {"15m": "BEAR", "1h": "MIXED",
                          "4h": "BULL", "1d": "MIXED"})
        self.assertEqual(result["entry"]["action"], "FLAT")

    def test_missing_timeframe_metrics_record_unknown_diagnostics(self):
        with patch("shadow_journal.evaluate", return_value=decision()):
            result = record_snapshot(self.path, snapshot())
        self.assertIsNone(result["entry"]["observed_trends"])

    def test_observation_timestamp_is_recorded_at_or_after_closed_bar(self):
        with patch("shadow_journal.evaluate", return_value=decision()):
            out = record_snapshot(self.path, snapshot("2026-12-31T16:45:00+00:00"))
        self.assertIn("observed_utc", out["entry"])
        from datetime import datetime
        seen = datetime.fromisoformat(out["entry"]["observed_utc"])
        close = datetime.fromisoformat(out["entry"]["bar_close_utc"])
        self.assertGreaterEqual(seen, close)

    def test_new_closed_bar_appends_once(self):
        with patch("shadow_journal.evaluate", return_value=decision()):
            record_snapshot(self.path, snapshot())
            result = record_snapshot(self.path, snapshot("2026-12-31T17:00:00+00:00"))
        self.assertEqual(result["total_entries"], 2)

    def test_missing_observation_periods_are_recorded_not_backfilled(self):
        with patch("shadow_journal.evaluate", return_value=decision()):
            first = record_snapshot(self.path, snapshot("2026-12-31T16:30:00+00:00"))
            later = record_snapshot(self.path, snapshot("2026-12-31T17:15:00+00:00"))
        self.assertEqual(first["entry"]["missed_closed_candles_since_previous"], 0)
        self.assertEqual(later["entry"]["missed_closed_candles_since_previous"], 2)
        self.assertEqual(len(load_journal(self.path)["entries"]), 2)

    def test_observation_lag_reported(self):
        with patch("shadow_journal.evaluate", return_value=decision()):
            item = record_snapshot(self.path, snapshot())["entry"]
        self.assertGreaterEqual(item["observation_lag_seconds"], 0)
        self.assertIn("observation_timely_for_same_interval", item)

    def test_out_of_order_snapshot_blocked(self):
        with patch("shadow_journal.evaluate", return_value=decision()):
            record_snapshot(self.path, snapshot())
            with self.assertRaisesRegex(ValueError, "Out-of-order"):
                record_snapshot(self.path, snapshot("2026-12-31T16:30:00+00:00"))
        self.assertEqual(len(load_journal(self.path)["entries"]), 1)

    def test_conflicting_same_bar_blocked(self):
        with patch("shadow_journal.evaluate", side_effect=[decision("FLAT"), decision("WATCH_LONG")]):
            record_snapshot(self.path, snapshot())
            with self.assertRaisesRegex(ValueError, "Conflicting decisions"):
                record_snapshot(self.path, snapshot())

    def test_bad_data_cannot_create_signal(self):
        with patch("shadow_journal.evaluate") as model:
            with self.assertRaises(ValueError):
                record_snapshot(self.path, snapshot(usable=False))
            model.assert_not_called()
        self.assertFalse(self.path.exists())

    def test_lock_prevents_concurrent_writers(self):
        with exclusive_lock(self.path):
            with self.assertRaises(FileExistsError):
                with exclusive_lock(self.path):
                    pass
        with exclusive_lock(self.path):
            pass

    def test_unexpected_trade_authority_fails_closed(self):
        with patch("shadow_journal.evaluate", return_value={
            **decision("WATCH_LONG"), "trade_authorized": True
        }):
            with self.assertRaisesRegex(ValueError, "Unexpected trading authority"):
                record_snapshot(self.path, snapshot())
        self.assertFalse(self.path.exists())

    def test_corrupted_journal_rejected(self):
        self.path.write_text('{"schema": 99, "entries": []}', encoding="utf-8")
        with self.assertRaises(ValueError):
            load_journal(self.path)

    def test_unaligned_timestamp_rejected(self):
        with self.assertRaisesRegex(ValueError, "Unaligned"):
            record_snapshot(self.path, snapshot("2026-12-31T16:46:00+00:00"))


if __name__ == "__main__":
    unittest.main()
