import copy
import unittest
from datetime import datetime, timezone

from crypto_market import BAR_SECONDS
from daily_folds import daily_folds


def history(days=3):
    end = 200 * 86400
    result = {}
    count = {"15m": 800, "1h": 400, "4h": 250, "1d": 150}
    for tf, step in BAR_SECONDS.items():
        price = 50000
        bars = []
        for k in range(count[tf], 0, -1):
            ts = end - step * k
            bars.append({"start": str(ts), "open": str(price),
                         "high": str(price + 10), "low": str(price - 10),
                         "close": str(price + 1), "volume": "100"})
            price += 1
        result[tf] = bars
    return {"schema": 1, "product_id": "BIP-20DEC30-CDE",
            "as_of_utc": datetime.fromtimestamp(end, tz=timezone.utc).isoformat(),
            "research_days": days, "timeframes": result}


class DailyFoldTests(unittest.TestCase):
    def test_reports_each_independent_day(self):
        out = daily_folds(history())
        self.assertEqual(out["mode"], "OFFLINE_INDEPENDENT_DAILY_FOLDS")
        self.assertEqual(out["days"], 3)
        self.assertEqual(len(out["windows"]), 3)
        for day in out["windows"]:
            self.assertEqual(day["bars_processed"], 96)
            self.assertIn("estimated_return_pct", day)
            self.assertIn("has_open_position_at_window_end", day)

    def test_future_candles_cannot_modify_earlier_fold(self):
        dataset = history()
        earlier = daily_folds(dataset)["windows"][0]
        altered = copy.deepcopy(dataset)
        # Mutate the final 15m bar, after first fold's cutoff.
        last = altered["timeframes"]["15m"][-1]
        last["close"] = str(int(last["open"]) + 2)
        updated = daily_folds(altered)["windows"][0]
        self.assertEqual(earlier, updated)

    def test_missing_execution_interval_is_rejected(self):
        dataset = history()
        del dataset["timeframes"]["15m"][-40]
        with self.assertRaisesRegex(ValueError, "Missing 15m candle"):
            daily_folds(dataset)

    def test_rejects_invalid_window_count(self):
        with self.assertRaises(ValueError):
            daily_folds(history(days=1))


if __name__ == "__main__":
    unittest.main()
