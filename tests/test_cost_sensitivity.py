import unittest
from datetime import datetime, timezone
from decimal import Decimal

from cost_sensitivity import benchmark, cost_sensitivity, SCENARIOS
from crypto_market import BAR_SECONDS


def research_history():
    as_of = 200 * 86400
    rows = {}
    for tf, step in BAR_SECONDS.items():
        count = {"15m": 500, "1h": 350, "4h": 200, "1d": 120}[tf]
        end = as_of - as_of % step
        series = []
        for k in range(count, 0, -1):
            t = end - step*k
            px = 45000 + count - k
            series.append({"start": str(t), "open": str(px),
                           "high": str(px + 8), "low": str(px - 8),
                           "close": str(px + 1), "volume": "100"})
        rows[tf] = series
    return {"schema": 1, "product_id": "BIP-20DEC30-CDE",
            "as_of_utc": datetime.fromtimestamp(as_of, timezone.utc).isoformat(),
            "research_days": 1, "timeframes": rows}


class SensitivityTests(unittest.TestCase):
    def test_benchmark_compares_same_historical_window(self):
        r = benchmark(research_history(), "10000")
        self.assertGreater(Decimal(r["btc_price_return_pct"]), Decimal("0"))
        self.assertIn("not risk-matched", r["caveat"].lower())

    def test_sensitivity_runs_all_scenarios_without_exchange(self):
        r = cost_sensitivity(research_history())
        self.assertEqual(r["mode"], "OFFLINE_RESEARCH_SENSITIVITY")
        self.assertEqual(len(r["scenarios"]), len(SCENARIOS))
        self.assertEqual([x["name"] for x in r["scenarios"]], [s[0] for s in SCENARIOS])
        for x in r["scenarios"]:
            self.assertIn("realized_cash_change_usd", x)
            self.assertIn("has_open_position", x)

    def test_zero_or_negative_benchmark_equity_rejected(self):
        with self.assertRaises(ValueError):
            benchmark(research_history(), "0")
        with self.assertRaises(ValueError):
            benchmark(research_history(), "-1")

    def test_benchmark_missing_execution_bar_fails(self):
        h = research_history()
        del h["timeframes"]["15m"][-10]
        with self.assertRaisesRegex(ValueError, "contiguous"):
            benchmark(h, "10000")


if __name__ == "__main__":
    unittest.main()
