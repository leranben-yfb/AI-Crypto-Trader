import unittest
from decimal import Decimal
from paper_analytics import summarize_journal

def entry(fee="1", t=0, side="LONG"):
    return {"type": "ENTRY", "time": t, "side": side,
            "contracts": 1, "price": "50000", "fee": fee}

def exit(gross="10", exit_fee="1", cash="10008", t=900, side="LONG"):
    return {"type": "EXIT", "time": t, "side": side,
            "contracts": 1, "price": "51000", "reason": "TARGET",
            "gross_pnl": gross, "exit_fee": exit_fee,
            "exit_net_pnl": str(Decimal(gross)-Decimal(exit_fee)), "cash": cash}

class AttributionTests(unittest.TestCase):
    def test_round_trip_includes_entry_and_exit_fees(self):
        result = summarize_journal([entry(), exit()], "10000")
        self.assertEqual(result["closed_trade_net_pnl_usd"], "8")
        self.assertEqual(result["total_fees_usd"], "2")
        self.assertEqual(result["realized_cash_change_usd"], "8")
        self.assertEqual(result["winners"], 1)

    def test_no_trades_is_valid(self):
        result = summarize_journal([{"type": "SIGNAL"}], "10000")
        self.assertEqual(result["closed_trades"], 0)
        self.assertIsNone(result["win_rate_pct"])

    def test_open_entry_fee_does_not_count_as_closed_net(self):
        result = summarize_journal([entry()], "10000")
        self.assertTrue(result["open_position"])
        self.assertEqual(result["closed_trade_net_pnl_usd"], "0")
        self.assertEqual(result["realized_cash_change_usd"], "-1")

    def test_exit_without_entry_rejected(self):
        with self.assertRaises(ValueError):
            summarize_journal([exit()], "10000")

    def test_cash_mismatch_rejected(self):
        with self.assertRaisesRegex(ValueError, "Ledger cash"):
            summarize_journal([entry(), exit(cash="10009")], "10000")

    def test_wrong_side_rejected(self):
        with self.assertRaises(ValueError):
            summarize_journal([entry(), exit(side="SHORT")], "10000")

    def test_invalid_commission_rejected(self):
        with self.assertRaises(ValueError):
            summarize_journal([entry(fee="-1")], "10000")

    def test_fee_overstatement_avoided(self):
        # EXIT journal's exit_net_pnl has already deducted exit fee;
        # only the entry fee should be deducted again.
        out = summarize_journal([entry(fee="2"), exit(gross="20", exit_fee="3", cash="10015")], "10000")
        self.assertEqual(out["closed_trade_net_pnl_usd"], "15")
        self.assertEqual(out["total_fees_usd"], "5")

if __name__ == "__main__":
    unittest.main()
