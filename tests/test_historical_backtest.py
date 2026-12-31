"""Tests for read-only history ingestion and strictly past-only backtesting."""
import copy
import unittest
from datetime import datetime, timezone
from unittest.mock import Mock

from crypto_market import BAR_SECONDS
from historical_data import collect_history, fetch_history
from historical_backtest import decode, asof_market, run_backtest

AS_OF = 200 * 86400


def data_row(start, close):
    return {"start": str(start), "open": str(close),
            "high": str(close + 3), "low": str(close - 3),
            "close": str(close + 1), "volume": "100"}


def fake_history(research_days=1):
    rows = {}
    # Independent past-looking histories with sufficient warm-up observations.
    for tf, step in BAR_SECONDS.items():
        count = {"15m": 500, "1h": 350, "4h": 200, "1d": 120}[tf]
        ends = AS_OF - (AS_OF % step)
        records = []
        for n in range(count, 0, -1):
            start = ends - step*n
            close = 50000 + (count-n)*5
            records.append(data_row(start, close))
        rows[tf] = records
    return {"schema": 1, "product_id": "BIP-20DEC30-CDE",
            "as_of_utc": datetime.fromtimestamp(AS_OF, timezone.utc).isoformat(),
            "research_days": research_days, "timeframes": rows}


class HistoryBacktestTests(unittest.TestCase):
    def test_paged_candles_exact_boundaries(self):
        client = Mock()
        def history(**kwargs):
            step = 900
            return {"candles": [data_row(t, 100) for t in
                                range(int(kwargs["start"]), int(kwargs["end"]), step)]}
        client.get_candles.side_effect = history
        bars = fetch_history(client, "15m", start=0, end=900*120, page_bars=60)
        self.assertEqual(len(bars), 120)
        self.assertEqual(client.get_candles.call_count, 2)
        self.assertEqual(bars[-1].start, 900*119)

    def test_history_rejects_invalid_window(self):
        client = Mock()
        with self.assertRaises(ValueError):
            fetch_history(client, "15m", start=1, end=900)

    def test_asof_excludes_future_higher_timeframe_bars(self):
        payload = fake_history()
        frames = decode(payload)
        cutoff = AS_OF - 3600
        before = asof_market(frames, cutoff)
        # Append a future 4-hour candle. It must not change an earlier decision.
        from crypto_market import Bar
        from decimal import Decimal
        step = BAR_SECONDS["4h"]
        frames["4h"].append(Bar(AS_OF, Decimal("1"), Decimal("999999"),
                                  Decimal("1"), Decimal("999999"), Decimal("100")))
        after = asof_market(frames, cutoff)
        self.assertEqual(before, after)

    def test_backtest_is_explicitly_offline(self):
        result = run_backtest(fake_history())
        self.assertEqual(result["mode"], "OFFLINE_PAPER_BACKTEST")
        self.assertEqual(result["bars_processed"], 96)
        self.assertEqual(sum(result["decisions"].values()), 96)
        self.assertIn("simulator", result)
        self.assertIn("journal", result)
        self.assertIn("performance", result)
        self.assertIn("trades", result)
        self.assertEqual(result["performance"]["realized_cash_change_usd"],
                         result["simulator"]["realized_pnl_usd"])

    def test_explicit_research_evaluator_is_used_without_live_authority(self):
        from research_pullback import MODEL, evaluate_pullback
        result = run_backtest(fake_history(), research_evaluator=evaluate_pullback)
        self.assertFalse(result["trade_authorized"])
        self.assertEqual(result["research_model_ids"], [MODEL])
        self.assertEqual(sum(result["decisions"].values()), 96)

    def test_historical_evaluator_cannot_grant_trade_authority(self):
        def unsafe(_market):
            return {"model": "UNSAFE", "action": "WATCH_LONG",
                    "trade_authorized": True}
        with self.assertRaisesRegex(ValueError, "unexpectedly permits live"):
            run_backtest(fake_history(), research_evaluator=unsafe)

    def test_backtest_refuses_execution_candle_gap(self):
        payload = fake_history()
        # Remove one within the most recent day.
        del payload["timeframes"]["15m"][-20]
        with self.assertRaisesRegex(ValueError, "Missing 15m candle"):
            run_backtest(payload)

    def test_backtest_ignores_future_data_overrides(self):
        payload = fake_history()
        original = run_backtest(payload)
        modified = copy.deepcopy(payload)
        # Alter a candle after the point-in-time history cutoff; it is excluded
        # by the collector/decode closed-bar gate.
        modified["timeframes"]["1h"].append(data_row(AS_OF, 999999))
        later = run_backtest(modified)
        self.assertEqual(original["decisions"], later["decisions"])
        self.assertEqual(original["simulator"], later["simulator"])

    def test_history_collects_exact_four_timeframes(self):
        client = Mock()
        client.get_candles.return_value = {"candles": []}
        payload = collect_history(client, as_of=AS_OF, days=1)
        self.assertEqual(set(payload["timeframes"]), set(BAR_SECONDS))
        self.assertGreater(client.get_candles.call_count, 4)


if __name__ == "__main__":
    unittest.main()
