"""Historical BTC gate study must preserve actual model and no future leakage."""
import copy
import unittest
from datetime import datetime, timezone

from crypto_market import BAR_SECONDS
from historical_gate_study import gate_study

END = 200 * 86400


def history(days=1):
    frames = {}
    for tf, step in BAR_SECONDS.items():
        n = {"15m": 500, "1h": 350, "4h": 200, "1d": 120}[tf]
        frame = []
        for k in range(n):
            t = END - (n-k)*step
            close = 50000 + k * 5
            frame.append({"start": t, "open": str(close), "high": str(close+10),
                          "low": str(close-10), "close": str(close),
                          "volume": "100"})
        frames[tf] = frame
    return {
        "schema": 1, "product_id": "BIP-20DEC30-CDE",
        "as_of_utc": datetime.fromtimestamp(END, timezone.utc).isoformat(),
        "research_days": days, "timeframes": frames
    }


class HistoricalGateStudyTests(unittest.TestCase):
    def test_splits_all_closed_decisions_without_dropping_any(self):
        report = gate_study(history())
        total = report["full_history"]["decisions"]
        self.assertEqual(total, 96)
        self.assertEqual(report["earlier_segment"]["decisions"]
                         + report["later_segment"]["decisions"], total)
        self.assertEqual(sum(report["full_history"]["actions"].values()), total)
        self.assertFalse(report["trade_authorized"])

    def test_unchanged_original_model_and_temporal_order(self):
        report = gate_study(history())
        self.assertEqual(report["model"], "BTC_TREND_CONFIRM_RESEARCH_0.1")
        self.assertLess(report["earlier_segment"]["last_decision_close_utc"],
                        report["later_segment"]["first_decision_close_utc"])

    def test_future_candle_cannot_change_earlier_report(self):
        source = history()
        baseline = gate_study(source)
        changed = copy.deepcopy(source)
        changed["timeframes"]["1h"].append({
            "start": END, "open": "900000", "high": "900000",
            "low": "900000", "close": "900000", "volume": "100"})
        self.assertEqual(gate_study(changed), baseline)

    def test_rejects_missing_execution_candle(self):
        damaged = history()
        del damaged["timeframes"]["15m"][-15]
        with self.assertRaisesRegex(ValueError, "missing 15-minute"):
            gate_study(damaged)

    def test_rejects_invalid_split_or_product(self):
        for value in ("0", "1", "NaN"):
            with self.subTest(fraction=value), self.assertRaises(ValueError):
                gate_study(history(), holdout_fraction=value)
        wrong = history()
        wrong["product_id"] = "BTC-USD"
        with self.assertRaisesRegex(ValueError, "Unexpected BTC"):
            gate_study(wrong)

    def test_uses_no_coinbase_or_paper_order_adapter(self):
        import historical_gate_study
        self.assertFalse(hasattr(historical_gate_study, "RESTClient"))
        self.assertFalse(hasattr(historical_gate_study, "PaperLedger"))
        self.assertFalse(hasattr(historical_gate_study, "create_order"))


if __name__ == "__main__":
    unittest.main()
