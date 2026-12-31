"""Real persisted hypothetical fills, not fabricated forward performance."""
import json
import sqlite3
from contextlib import closing
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

from crypto_market import Bar
from forward_paper_audit import audit_forward_paper
from paper_simulator import PaperOrder
from persistent_paper import PaperLedger


def bar(t, *, o=100, h=103, l=96, c=101):
    return Bar(t, Decimal(str(o)), Decimal(str(h)),
               Decimal(str(l)), Decimal(str(c)), Decimal("100"))


class ForwardPaperAuditTests(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.path = Path(self.t.name) / "paper.sqlite"

    def tearDown(self):
        self.t.cleanup()

    def open_position(self, *, close=False, short=False, fee="0.001"):
        side = "SHORT" if short else "LONG"
        stop, target = ("110", "90") if short else ("90", "110")
        with PaperLedger(self.path, fee_rate=fee, slippage_bps="0") as paper:
            paper.enqueue_observed(PaperOrder(side, 1, Decimal(stop), Decimal(target)),
                                   signal_close=900, observed_ts=901, signal_id="test-1")
            paper.advance(bar(900))
            paper.advance(bar(1800))
            if close:
                if short:
                    paper.advance(bar(2700, o=100, h=105, l=89, c=94))
                else:
                    paper.advance(bar(2700, o=100, h=112, l=99, c=111))

    def test_absent_file_does_not_create_ledger(self):
        report = audit_forward_paper(self.path)
        self.assertEqual(report["status"], "NO_LEDGER")
        self.assertFalse(self.path.exists())
        self.assertFalse(report["trade_authorized"])

    def test_zero_trades_no_fake_win_rate(self):
        with PaperLedger(self.path):
            pass
        report = audit_forward_paper(self.path)
        self.assertEqual(report["status"], "NO_COMPLETED_PAPER_TRADES")
        self.assertIsNone(report["win_rate_pct"])
        self.assertIsNone(report["win_rate_wilson_95pct"])
        self.assertEqual(report["hypothetical_cash_usd"], "10000")
        self.assertFalse(report["trade_authorized"])

    def test_actual_long_entry_and_exit_reconcile_after_restart(self):
        self.open_position(close=True)
        first = audit_forward_paper(self.path)
        again = audit_forward_paper(self.path)
        self.assertEqual(first, again)
        self.assertEqual(first["closed_trades"], 1)
        self.assertEqual(first["event_counts"]["ENTRY"], 1)
        self.assertEqual(first["event_counts"]["EXIT"], 1)
        self.assertEqual(first["by_side"]["LONG"]["closed_trades"], 1)
        self.assertEqual(first["by_side"]["SHORT"]["closed_trades"], 0)
        self.assertGreater(Decimal(first["closed_trade_net_pnl_usd"]), Decimal(0))
        self.assertEqual(first["win_rate_pct"], "100")
        self.assertGreater(first["win_rate_wilson_95pct"]["lower_pct"], 0)
        self.assertLess(first["win_rate_wilson_95pct"]["lower_pct"], 50)
        self.assertFalse(first["trade_authorized"])

    def test_short_side_reconciliation(self):
        self.open_position(close=True, short=True)
        report = audit_forward_paper(self.path)
        self.assertEqual(report["closed_trades"], 1)
        self.assertEqual(report["by_side"]["SHORT"]["closed_trades"], 1)

    def test_unrealized_open_position_not_closed_profit(self):
        self.open_position(close=False)
        report = audit_forward_paper(self.path)
        self.assertTrue(report["open_paper_position"])
        self.assertEqual(report["closed_trades"], 0)
        self.assertNotEqual(report["hypothetical_cash_usd"],
                            report["hypothetical_mark_to_market_equity_usd"])

    def test_pending_paper_order_is_not_a_fill(self):
        with PaperLedger(self.path) as paper:
            paper.enqueue_observed(
                PaperOrder("LONG", 1, Decimal("90"), Decimal("110")),
                signal_close=900, observed_ts=901, signal_id="pending")
        report = audit_forward_paper(self.path)
        self.assertTrue(report["pending_paper_entry"])
        self.assertEqual(report["event_counts"], {"INTENT": 1})
        self.assertEqual(report["closed_trades"], 0)

    def test_tampered_account_cash_rejected_without_writes(self):
        self.open_position(close=True)
        with closing(sqlite3.connect(self.path)) as conn:
            row = conn.execute("SELECT state FROM account WHERE id=1").fetchone()
            state = json.loads(row[0])
            state["cash"] = "999999"
            conn.execute("UPDATE account SET state=? WHERE id=1", (json.dumps(state),))
            conn.commit()
        with self.assertRaisesRegex(ValueError, "reconcile"):
            audit_forward_paper(self.path)

    def test_deleted_exit_event_cannot_hide_closed_trades(self):
        self.open_position(close=True)
        with closing(sqlite3.connect(self.path)) as conn:
            conn.execute("DELETE FROM events WHERE kind='EXIT'")
            conn.commit()
        with self.assertRaisesRegex(ValueError, "does not match"):
            audit_forward_paper(self.path)

    def test_ledger_state_unchanged_by_auditor(self):
        self.open_position(close=True)
        with closing(sqlite3.connect(self.path)) as conn:
            original = conn.execute("SELECT state FROM account WHERE id=1").fetchone()[0]
            count = conn.execute("SELECT COUNT(*) FROM events").fetchone()[0]
        audit_forward_paper(self.path)
        with closing(sqlite3.connect(self.path)) as conn:
            self.assertEqual(conn.execute("SELECT state FROM account WHERE id=1").fetchone()[0], original)
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM events").fetchone()[0], count)

    def test_no_exchange_or_mutable_paper_ledger_adapter(self):
        import forward_paper_audit
        self.assertFalse(hasattr(forward_paper_audit, "RESTClient"))
        self.assertFalse(hasattr(forward_paper_audit, "PaperLedger"))
        self.assertFalse(hasattr(forward_paper_audit, "create_order"))


if __name__ == "__main__":
    unittest.main()
