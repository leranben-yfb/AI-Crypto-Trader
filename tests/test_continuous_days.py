import unittest
from datetime import datetime, timezone
from unittest.mock import patch

from continuous_days import continuous_days, SECONDS_BAR, SECONDS_DAY
from crypto_market import BAR_SECONDS
from historical_backtest import run_backtest


END = 200 * SECONDS_DAY


def dataset(days=2):
    frames = {}
    sizes = {"15m": 500, "1h": 320, "4h": 180, "1d": 120}
    for tf, step in BAR_SECONDS.items():
        count = sizes[tf]
        bars = []
        for n in range(count, 0, -1):
            ts = END - n * step
            p = 50000 + (count - n) * 2
            bars.append({"start": str(ts), "open": str(p), "high": str(p+5),
                         "low": str(p-5), "close": str(p+1), "volume": "100"})
        frames[tf] = bars
    return {"schema": 1, "product_id": "BIP-20DEC30-CDE",
            "as_of_utc": datetime.fromtimestamp(END, tz=timezone.utc).isoformat(),
            "research_days": days, "timeframes": frames}


class ContinuousDailyTests(unittest.TestCase):
    def test_reconciles_to_uninterrupted_backtest(self):
        data = dataset()
        full = run_backtest(data)
        report = continuous_days(data)
        self.assertEqual(report["mode"], "OFFLINE_CONTINUOUS_PAPER_DAILY_REPORT")
        self.assertEqual(report["end_equity_usd"], full["simulator"]["equity_usd"])
        self.assertEqual(len(report["windows"]), 2)
        self.assertEqual(sum(x["closed_trades"] for x in report["windows"]),
                         full["performance"]["closed_trades"])

    def test_does_not_reset_equity_on_day_boundary(self):
        data = dataset()
        first = END - SECONDS_DAY * 2
        points = []
        for k in range(1, 193):
            ts = first + SECONDS_BAR * k
            eq = "10005" if k <= 96 else "10003"
            points.append({"timestamp": ts, "equity_usd": eq, "cash_usd": "10000",
                           "has_position": k < 192})
        fake = {"equity_curve": points,
                "journal": [{"type": "ENTRY", "time": first, "side": "LONG"},
                            {"type": "EXIT", "time": first+SECONDS_DAY, "side": "LONG"}],
                "performance": {"closed_trades": 1},
                "simulator": {"equity_usd": "10003"}}
        with patch("continuous_days.run_backtest", return_value=fake):
            report = continuous_days(data)
        self.assertEqual([x["mark_to_market_change_usd"] for x in report["windows"]],
                         ["5", "-2"])
        self.assertEqual(report["windows"][1]["opening_equity_usd"], "10005")
        self.assertTrue(report["windows"][0]["position_open_at_end"])
        self.assertFalse(report["windows"][1]["position_open_at_end"])
        self.assertEqual(report["total_mark_to_market_change_usd"], "3")

    def test_rejects_mismatched_end_equity(self):
        data = dataset()
        first = END - 2 * SECONDS_DAY
        fake = {"equity_curve": [
                    {"timestamp": first + k * SECONDS_BAR, "equity_usd": "10001",
                     "has_position": False} for k in range(1, 193)],
                "simulator": {"equity_usd": "10000"}, "performance": {"closed_trades": 0},
                "journal": []}
        with patch("continuous_days.run_backtest", return_value=fake):
            with self.assertRaises(ValueError):
                continuous_days(data)

    def test_no_exchange_or_order_imports(self):
        import continuous_days
        self.assertFalse(hasattr(continuous_days, "RESTClient"))
        self.assertFalse(hasattr(continuous_days, "create_order"))


if __name__ == "__main__":
    unittest.main()
