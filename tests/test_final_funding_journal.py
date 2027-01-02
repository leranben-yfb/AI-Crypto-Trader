"""Final venue rate captures: deduplicate and never invent missing hours."""
import tempfile
import unittest
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from unittest.mock import Mock

from final_funding_journal import (
    record_final_funding, read_history, parse_final_funding, funding_summary)
from run_final_funding_once import collect_latest


def utc(hour):
    return datetime(2026, 12, 31, hour, 12, tzinfo=timezone.utc)


def sample(hour=18, rate="0.000018"):
    return {"product": {
        "product_id": "BIP-20DEC30-CDE", "product_type": "FUTURE",
        "future_product_details": {
            "venue": "cde", "contract_size": "0.01",
            "funding_interval": "3600s",
            "funding_time": f"2026-12-31T{hour:02d}:00:00Z",
            "funding_rate": rate
        }
    }}


class FinalFundingTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "funding.json"

    def tearDown(self):
        self.temp.cleanup()

    def test_records_and_restarts_without_duplicate(self):
        one = record_final_funding(self.path, sample(), observed_at=utc(18))
        two = record_final_funding(self.path, sample(), observed_at=utc(19))
        self.assertEqual(one["status"], "RECORDED")
        self.assertEqual(two["status"], "ALREADY_RECORDED")
        self.assertEqual(len(read_history(self.path)["observations"]), 1)
        self.assertEqual(two["observation"]["first_observed_utc"], utc(18).isoformat())

    def test_gap_count_is_unknown_not_interpolated(self):
        record_final_funding(self.path, sample(16), observed_at=utc(18))
        result = record_final_funding(self.path, sample(18), observed_at=utc(18))
        self.assertEqual(result["missing_hourly_intervals_since_previous"], 1)
        summary = funding_summary(read_history(self.path))
        self.assertEqual(summary["observed_final_hours"], 2)
        self.assertEqual(summary["unobserved_hourly_intervals_between_records"], 1)

    def test_same_hour_conflicting_rate_refused(self):
        record_final_funding(self.path, sample(), observed_at=utc(18))
        with self.assertRaisesRegex(ValueError, "Conflicting"):
            record_final_funding(self.path, sample(rate="0.000123"), observed_at=utc(19))
        self.assertEqual(len(read_history(self.path)["observations"]), 1)

    def test_older_final_rate_refused(self):
        record_final_funding(self.path, sample(18), observed_at=utc(18))
        with self.assertRaisesRegex(ValueError, "Older final"):
            record_final_funding(self.path, sample(17), observed_at=utc(18))

    def test_invalid_product_and_future_timestamp_rejected(self):
        wrong = sample()
        wrong["product"]["product_id"] = "BTC-USD"
        with self.assertRaises(ValueError):
            parse_final_funding(wrong, observed_at=utc(18))
        with self.assertRaisesRegex(ValueError, "Future final"):
            parse_final_funding(sample(19), observed_at=utc(18))

    def test_nonfinite_rate_refused(self):
        with self.assertRaisesRegex(ValueError, "Invalid final"):
            parse_final_funding(sample(rate="NaN"), observed_at=utc(18))

    def test_only_product_get_used_no_orders(self):
        client = Mock()
        client.get_product.return_value = sample()
        result = collect_latest(client, self.path)
        self.assertEqual(result["history"]["observed_final_hours"], 1)
        client.get_product.assert_called_once_with("BIP-20DEC30-CDE")
        client.create_order.assert_not_called()
        client.cancel_orders.assert_not_called()

    def test_empty_journal_has_no_implied_rate(self):
        summary = funding_summary(read_history(self.path))
        self.assertEqual(summary["observed_final_hours"], 0)
        self.assertIsNone(summary["last_final_rate_fraction"])


if __name__ == "__main__":
    unittest.main()
