"""Inspect actual persisted simulated BTC trade lifecycle, never invent fills."""
import json
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

from crypto_market import Bar
from paper_simulator import PaperOrder
from persistent_paper import PaperLedger
from paper_trade_review import review_forward_trades


def bar(t, o=100, h=104, l=96, c=100):
    return Bar(t, Decimal(str(o)), Decimal(str(h)), Decimal(str(l)),
               Decimal(str(c)), Decimal("100"))


class PaperTradeReviewTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.path=Path(self.temp.name)/"paper.sqlite"

    def tearDown(self):
        self.temp.cleanup()

    def trade(self, side="SHORT", complete=True):
        stop,target=("110","90") if side=="SHORT" else ("90","110")
        with PaperLedger(self.path,fee_rate="0.001",slippage_bps="0") as paper:
            paper.enqueue_observed(PaperOrder(side,2,Decimal(stop),Decimal(target)),
                                   signal_close=900,observed_ts=905,
                                   signal_id="test-observed-btc-signal")
            paper.advance(bar(900))
            paper.advance(bar(1800))
            if complete:
                if side=="SHORT":
                    paper.advance(bar(2700,o=100,h=101,l=89,c=93))
                else:
                    paper.advance(bar(2700,o=100,h=111,l=99,c=108))

    def test_missing_ledger_read_only_and_unknown_trade(self):
        result=review_forward_trades(self.path)
        self.assertEqual(result["status"],"NO_LEDGER")
        self.assertFalse(self.path.exists())
        self.assertFalse(result["trade_authorized"])

    def test_empty_ledger_no_fabricated_winner(self):
        with PaperLedger(self.path):
            pass
        report=review_forward_trades(self.path)
        self.assertEqual(report["completed_trades"],0)
        self.assertEqual(report["status"],"NO_COMPLETED_PAPER_TRADES")
        self.assertEqual(report["trades"],[])

    def test_real_sqlite_short_round_trip_geometry_and_reconciliation(self):
        self.trade()
        first=review_forward_trades(self.path)
        self.assertEqual(first,review_forward_trades(self.path))
        self.assertEqual(first["completed_trades"],1)
        trade=first["trades"][0]
        self.assertEqual(trade["side"],"SHORT")
        self.assertEqual(trade["contracts"],2)
        self.assertEqual(trade["btc_equivalent"],"0.02")
        self.assertEqual(trade["exit_reason"],"TARGET")
        self.assertEqual(Decimal(trade["initial_paper_notional_usd"]),Decimal("2"))
        self.assertEqual(Decimal(trade["favorable_underlying_price_change_pct"]),Decimal("10"))
        self.assertEqual(trade["holding_candle_start_difference_minutes"],15)
        self.assertEqual(Decimal(trade["closed_net_pnl_usd"]),Decimal("0.19620"))
        self.assertEqual(Decimal(first["total_simulated_closed_net_pnl_usd"]),Decimal("0.19620"))
        self.assertFalse(first["trade_authorized"])

    def test_real_long_open_paper_position_not_counted_as_closed(self):
        self.trade(side="LONG",complete=False)
        result=review_forward_trades(self.path)
        self.assertTrue(result["has_open_simulated_position"])
        self.assertEqual(result["completed_trades"],0)
        self.assertEqual(result["trades"],[])

    def test_persisted_long_is_reported_as_long(self):
        self.trade(side="LONG")
        result=review_forward_trades(self.path)
        self.assertEqual(result["completed_trades"],1)
        self.assertEqual(result["trades"][0]["side"],"LONG")
        self.assertEqual(result["trades"][0]["exit_reason"],"TARGET")

    def test_pending_signal_never_counts_as_trade(self):
        with PaperLedger(self.path) as paper:
            paper.enqueue_observed(PaperOrder("SHORT",1,Decimal("110"),Decimal("90")),
                                   signal_close=900,observed_ts=906,signal_id="test-pending")
        result=review_forward_trades(self.path)
        self.assertTrue(result["pending_simulated_entry"])
        self.assertEqual(result["completed_trades"],0)

    def test_ledger_unmodified_by_trade_review(self):
        self.trade()
        with PaperLedger(self.path,fee_rate="0.001",slippage_bps="0") as paper:
            before=paper.events(),paper.snapshot()
        review_forward_trades(self.path)
        with PaperLedger(self.path,fee_rate="0.001",slippage_bps="0") as paper:
            after=paper.events(),paper.snapshot()
        self.assertEqual(before,after)

    def test_inconsistent_status_or_account_fails_closed(self):
        self.trade()
        with patch("paper_trade_review.audit_forward_paper",return_value={
            "status":"FORWARD_PAPER_TRADES_AUDITED_NOT_VALIDATED",
            "closed_trades":2,"hypothetical_cash_usd":"10000",
            "closed_trade_net_pnl_usd":"0",
            "open_paper_position":False,"pending_paper_entry":False}):
            with self.assertRaisesRegex(ValueError,"disagree"):
                review_forward_trades(self.path)

    def test_module_has_no_coinbase_or_paper_writer(self):
        import paper_trade_review
        self.assertFalse(hasattr(paper_trade_review,"RESTClient"))
        self.assertFalse(hasattr(paper_trade_review,"PaperLedger"))
        self.assertFalse(hasattr(paper_trade_review,"create_order"))


if __name__=="__main__":
    unittest.main()
