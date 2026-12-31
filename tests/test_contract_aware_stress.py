import unittest
from copy import deepcopy
from decimal import Decimal

from contract_aware_stress import compare_margin_shocks

SNAPSHOT = {
    "product_id": "BIP-20DEC30-CDE", "product_type": "FUTURE",
    "observed_at_utc": "2026-12-31T18:15:00Z", "price_increment": "5",
    "future_product_details": {
        "venue": "cde", "contract_root_unit": "BTC", "contract_size": "0.01",
        "funding_interval": "3600s", "funding_rate": "0.000018",
        "funding_time": "2026-12-31T18:00:00Z",
        "intraday_margin_rate": {"long_margin_rate": "0.100079", "short_margin_rate": "0.0999811"},
        "overnight_margin_rate": {"long_margin_rate": "0.21025", "short_margin_rate": "0.256625"}
    }
}


def run(side="LONG", **overrides):
    args = {"side":side, "reference_price":"50000", "contracts":1,
            "paper_equity":"10000", "shock_pcts":("0","5","10"),
            "funding_hours":1, "fee_rate":"0.001", "slippage_bps":"5"}
    args.update(overrides)
    return compare_margin_shocks(deepcopy(SNAPSHOT), **args)


class ContractAwareStressTests(unittest.TestCase):
    def test_long_shocks_increase_losses(self):
        r = run()
        values = [Decimal(row["net_scenario_pnl_usd"]) for row in r["scenarios"]]
        self.assertGreater(values[0], values[1])
        self.assertGreater(values[1], values[2])
        self.assertEqual(Decimal(r["scenarios"][1]["shocked_btc_reference_usd"]), Decimal("47500"))

    def test_short_shocks_increase_losses(self):
        r = run("SHORT")
        values = [Decimal(row["net_scenario_pnl_usd"]) for row in r["scenarios"]]
        self.assertGreater(values[0], values[1])
        self.assertGreater(values[1], values[2])
        self.assertEqual(Decimal(r["scenarios"][1]["shocked_btc_reference_usd"]), Decimal("52500"))

    def test_snapshot_collateral_rates_not_maintenance(self):
        row = run()["scenarios"][0]["reported_margin_rate_collateral_at_shocked_price"]
        self.assertEqual(Decimal(row["intraday"]["illustrative_collateral_usd"]), Decimal("50.0395"))
        self.assertEqual(Decimal(row["overnight"]["illustrative_collateral_usd"]), Decimal("105.125"))
        self.assertNotIn("liquidation_price",run())

    def test_funding_long_pay_short_receive_under_assumed_positive_rate(self):
        lon = run("LONG")["scenarios"][0]
        sho = run("SHORT")["scenarios"][0]
        self.assertGreater(Decimal(lon["hypothetical_funding_cost_usd"]), 0)
        self.assertLess(Decimal(sho["hypothetical_funding_cost_usd"]), 0)

    def test_zero_cost_and_move_produces_zero_net(self):
        r = run(shock_pcts=("0",),fee_rate="0",slippage_bps="0",funding_hours=0)
        self.assertEqual(Decimal(r["scenarios"][0]["net_scenario_pnl_usd"]),Decimal(0))

    def test_reject_invalid_scenarios(self):
        for overrides in (
            {"shock_pcts":()}, {"shock_pcts":("100",)}, {"shock_pcts":("-1",)},
            {"shock_pcts":("NaN",)}, {"fee_rate":"-1"},
            {"paper_equity":"0"}, {"slippage_bps":"9999"},
            {"funding_hours":169}, {"contracts":0},
            {"side":"BUY"}, {"reference_price":"50001"}
        ):
            with self.subTest(overrides=overrides):
                with self.assertRaises(ValueError):
                    run(**overrides)

    def test_no_coinbase_or_paper_ledger_access(self):
        import contract_aware_stress
        self.assertFalse(hasattr(contract_aware_stress, "RESTClient"))
        self.assertFalse(hasattr(contract_aware_stress, "PaperLedger"))

if __name__=="__main__":
    unittest.main()
