import unittest
from copy import deepcopy
from decimal import Decimal
from venue_terms import contract_terms

SAMPLE={
    "product_id":"BIP-20DEC30-CDE",
    "product_type":"FUTURE",
    "observed_at_utc":"2026-12-31T18:15:00Z",
    "price_increment":"5",
    "future_product_details":{
        "contract_size":"0.01","contract_root_unit":"BTC",
        "funding_interval":"3600s","funding_rate":"0.000018",
        "funding_time":"2026-12-31T18:00:00Z",
        "contract_expiry":"2089-12-30T16:00:00Z","venue":"cde",
        "intraday_margin_rate":{"long_margin_rate":"0.100079","short_margin_rate":"0.0999811"},
        "overnight_margin_rate":{"long_margin_rate":"0.21025","short_margin_rate":"0.256625"}
    }
}

class VenueTermsTests(unittest.TestCase):
    def test_reported_rates_and_one_hour_funding(self):
        r=contract_terms(deepcopy(SAMPLE),reference_price="50000",contracts=1)
        self.assertEqual(r["reference_notional_usd"],"500.00")
        self.assertEqual(Decimal(r["reported_collateral_rate_scenarios"]["intraday"]["long"]["estimated_collateral_usd"]),Decimal("50.0395"))
        self.assertEqual(Decimal(r["reported_collateral_rate_scenarios"]["overnight"]["long"]["estimated_collateral_usd"]),Decimal("105.125"))
        self.assertEqual(Decimal(r["one_hour_funding_example_if_rate_repeats_usd"]["long_cost"]),Decimal("0.009"))
        self.assertIn("not live rates",r["warning"])

    def test_short_overnight_more_than_intraday(self):
        r=contract_terms(deepcopy(SAMPLE),reference_price="50000")
        overnight=Decimal(r["reported_collateral_rate_scenarios"]["overnight"]["short"]["estimated_collateral_usd"])
        intraday=Decimal(r["reported_collateral_rate_scenarios"]["intraday"]["short"]["estimated_collateral_usd"])
        self.assertGreater(overnight,intraday)

    def test_reject_unexpected_product(self):
        s=deepcopy(SAMPLE);s["product_id"]="BTC-USD"
        with self.assertRaises(ValueError):
            contract_terms(s,reference_price="50000")

    def test_reject_bad_tick_or_contracts(self):
        with self.assertRaises(ValueError):
            contract_terms(deepcopy(SAMPLE),reference_price="50001")
        with self.assertRaises(ValueError):
            contract_terms(deepcopy(SAMPLE),reference_price="50000",contracts=0)

    def test_reject_unreasonable_margins(self):
        s=deepcopy(SAMPLE);s["future_product_details"]["overnight_margin_rate"]["long_margin_rate"]="2"
        with self.assertRaises(ValueError):
            contract_terms(s,reference_price="50000")

    def test_no_liquidation_or_maintenance_claim(self):
        r=contract_terms(deepcopy(SAMPLE),reference_price="50000")
        self.assertNotIn("liquidation_price",r)
        self.assertNotIn("maintenance_margin",r)

if __name__=="__main__":
    unittest.main()
