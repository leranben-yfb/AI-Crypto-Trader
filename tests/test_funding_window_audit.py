"""Reject unknown hours when retrospectively reconstructing funding."""
import tempfile
import unittest
from datetime import datetime,timezone
from pathlib import Path
from decimal import Decimal

from final_funding_journal import record_final_funding, read_history
from funding_window_audit import funding_window_audit

def t(hour):
    return datetime(2026,12,31,hour,20,tzinfo=timezone.utc)

def product(hour,rate="0.000018"):
    return {"product_id":"BIP-20DEC30-CDE","product_type":"FUTURE",
      "future_product_details":{"venue":"cde","funding_interval":"3600s",
      "funding_time":f"2026-12-31T{hour:02d}:00:00Z","funding_rate":rate}}

def audit(history,**updates):
    args={"start_utc":"2026-12-31T16:00:00Z","end_utc":"2026-12-31T18:00:00Z",
          "side":"LONG","contracts":1,"reference_btc_usd":"50000"}
    args.update(updates)
    return funding_window_audit(history,**args)

class FundingWindowAuditTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.path=Path(self.temp.name)/"history.json"

    def tearDown(self):
        self.temp.cleanup()

    def test_missing_hour_blocks_funding_estimate(self):
        record_final_funding(self.path,product(18),observed_at=t(18))
        output=audit(read_history(self.path))
        self.assertEqual(output["status"],"INCOMPLETE_UNKNOWN_FUNDING")
        self.assertIsNone(output["retrospective_signed_funding_cost_usd"])
        self.assertEqual(output["observed_required_hours"],1)
        self.assertEqual(output["missing_required_hours_utc"],["2026-12-31T17:00:00+00:00"])

    def test_complete_history_can_calculate_after_fact(self):
        record_final_funding(self.path,product(17),observed_at=t(17))
        record_final_funding(self.path,product(18,rate="-0.000004"),observed_at=t(18))
        output=audit(read_history(self.path))
        self.assertTrue(output["coverage_complete"])
        self.assertEqual(Decimal(output["retrospective_signed_funding_cost_usd"]),Decimal("0.007"))

    def test_short_signed_payment_reverses(self):
        record_final_funding(self.path,product(17),observed_at=t(17))
        record_final_funding(self.path,product(18),observed_at=t(18))
        long=audit(read_history(self.path))
        short=audit(read_history(self.path),side="SHORT")
        self.assertEqual(Decimal(long["retrospective_signed_funding_cost_usd"]),
                         -Decimal(short["retrospective_signed_funding_cost_usd"]))

    def test_empty_journal_is_unknown_not_zero(self):
        output=audit(read_history(self.path))
        self.assertEqual(output["observed_required_hours"],0)
        self.assertIsNone(output["retrospective_signed_funding_cost_usd"])

    def test_wrong_window_not_accepted(self):
        with self.assertRaises(ValueError):
            audit(read_history(self.path),end_utc="2026-12-31T16:00:00Z")
        with self.assertRaises(ValueError):
            audit(read_history(self.path),start_utc="2026-12-31T16:01:00Z")

    def test_nonfinite_saved_rate_is_rejected_before_calculation(self):
        history={"schema":1,"product_id":"BIP-20DEC30-CDE","observations":[{
            "funding_time_utc":"2026-12-31T18:00:00Z",
            "first_observed_utc":"2026-12-31T18:20:00Z",
            "final_rate_fraction":"NaN"}]}
        with self.assertRaisesRegex(ValueError,"Invalid final rate"):
            audit(history)

    def test_duplicate_hour_refused(self):
        history={"schema":1,"product_id":"BIP-20DEC30-CDE","observations":[{
            "funding_time_utc":"2026-12-31T18:00:00Z",
            "first_observed_utc":"2026-12-31T18:20:00Z",
            "final_rate_fraction":"0.00001"}]*2}
        with self.assertRaisesRegex(ValueError,"Duplicate"):
            audit(history)

    def test_invalid_cost_parameters_refused(self):
        for kw in ({"contracts":0},{"reference_btc_usd":"NaN"},{"reference_btc_usd":"-1"},
                   {"side":"BUY"}):
            with self.subTest(kw=kw),self.assertRaises(ValueError):
                audit(read_history(self.path),**kw)

if __name__=="__main__":
    unittest.main()
