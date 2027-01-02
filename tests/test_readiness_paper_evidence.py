"""The maturity report must be grounded in the saved genuine paper-fill ledger."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from persistent_paper import PaperLedger
from run_research_readiness import readiness_report


class ReadinessPaperEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.root = Path(self.t.name)
        self.ledger = self.root / "paper.sqlite"
        self.journal = self.root / "shadow.json"
        self.funding = self.root / "funding.json"
        self.heartbeat = self.root / "beat.json"

    def tearDown(self):
        self.t.cleanup()

    def report(self):
        return readiness_report(ledger=self.ledger,
                                journal=self.journal,
                                funding_journal=self.funding,
                                heartbeat=self.heartbeat)

    def test_empty_hypothetical_account_is_not_profitable_evidence(self):
        with PaperLedger(self.ledger):
            pass
        result = self.report()
        evidence = result["genuine_forward_paper_evidence"]
        self.assertEqual(evidence["status"], "NO_COMPLETED_PAPER_TRADES")
        self.assertEqual(evidence["closed_trades"], 0)
        self.assertIsNone(evidence["win_rate_wilson_95pct"])
        self.assertFalse(result["trade_authorized"])

    def test_missing_account_stays_unavailable_and_not_authorized(self):
        result = self.report()
        self.assertEqual(result["genuine_forward_paper_evidence"]["status"], "NO_LEDGER")
        self.assertFalse(result["trade_authorized"])

    def test_conflicting_health_and_fill_count_fails_closed(self):
        with PaperLedger(self.ledger):
            pass
        forged = {"status": "FORWARD_PAPER_TRADES_AUDITED_NOT_VALIDATED",
                  "closed_trades": 1, "trade_authorized": False}
        with patch("run_research_readiness.audit_forward_paper", return_value=forged):
            with self.assertRaisesRegex(ValueError, "disagree|reconcile"):
                self.report()

    def test_no_live_exchange_adapter(self):
        import run_research_readiness
        self.assertFalse(hasattr(run_research_readiness, "RESTClient"))
        self.assertFalse(hasattr(run_research_readiness, "create_order"))


if __name__ == "__main__":
    unittest.main()
