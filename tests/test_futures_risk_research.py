import unittest
from decimal import Decimal
from futures_risk_research import stress_position

BASE=dict(contracts=1,entry_price="50000",initial_paper_equity="10000",
          adverse_move_pct="5",hours_held=24,hourly_funding_rate="0.0001",
          maintenance_fraction="0.10",fee_rate_per_side="0.001",
          slippage_bps_per_side="5")


class FuturesStressTests(unittest.TestCase):
    def test_long_price_drop_is_a_loss(self):
        result=stress_position(side="LONG",**BASE)
        self.assertLess(Decimal(result["net_hypothetical_pnl_usd"]),0)
        self.assertEqual(result["shocked_reference_usd"],"47500.00")
        self.assertFalse(result["below_assumed_maintenance"])

    def test_short_price_rise_is_a_loss(self):
        result=stress_position(side="SHORT",**BASE)
        self.assertLess(Decimal(result["net_hypothetical_pnl_usd"]),0)
        self.assertEqual(result["shocked_reference_usd"],"52500.00")

    def test_positive_funding_paid_by_long_received_by_short(self):
        long=stress_position(side="LONG",**BASE)
        short=stress_position(side="SHORT",**BASE)
        self.assertGreater(Decimal(long["signed_funding_cost_usd"]),0)
        self.assertLess(Decimal(short["signed_funding_cost_usd"]),0)

    def test_negative_funding_reverses_sign(self):
        opts={**BASE,"hourly_funding_rate":"-0.0001"}
        self.assertLess(Decimal(stress_position(side="LONG",**opts)["signed_funding_cost_usd"]),0)

    def test_fee_and_slippage_reduce_stressed_equity(self):
        zero=stress_position(side="LONG",**{**BASE,
                 "fee_rate_per_side":"0","slippage_bps_per_side":"0"})
        costly=stress_position(side="LONG",**BASE)
        self.assertLess(Decimal(costly["stressed_paper_equity_usd"]),
                        Decimal(zero["stressed_paper_equity_usd"]))

    def test_margin_threshold_is_an_assumption_not_liquidation_price(self):
        opts={**BASE,"initial_paper_equity":"100","adverse_move_pct":"50"}
        result=stress_position(side="LONG",**opts)
        self.assertTrue(result["below_assumed_maintenance"])
        self.assertIn("Not a Coinbase margin model",result["warning"])

    def test_reject_invalid_or_nonfinite_inputs(self):
        for override in (
            {"side":"BUY"},{"contracts":0},{"contracts":1.5},
            {"entry_price":"NaN"},{"initial_paper_equity":"-1"},
            {"maintenance_fraction":"1"},{"adverse_move_pct":"100"},
            {"hours_held":-2},{"hourly_funding_rate":"0.1"},
            {"slippage_bps_per_side":"600"}):
            with self.subTest(override=override):
                args={**BASE,"side":"LONG",**override}
                with self.assertRaises(ValueError):
                    stress_position(**args)

    def test_zero_shock_zero_cost_zero_funding_no_pnl(self):
        opts={**BASE,"adverse_move_pct":"0","fee_rate_per_side":"0",
              "slippage_bps_per_side":"0","hourly_funding_rate":"0"}
        result=stress_position(side="LONG",**opts)
        self.assertEqual(Decimal(result["net_hypothetical_pnl_usd"]),Decimal(0))

if __name__=="__main__":
    unittest.main()
