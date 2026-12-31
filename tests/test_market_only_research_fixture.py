"""Market-only Coinbase BTC historical fixture is a finite observed sample.

No live Coinbase account, no trade privileges, no private account information.
Old warmup missing bars are preserved; the execution window MUST be complete.
"""
import unittest
from datetime import datetime
from pathlib import Path

from historical_data import load_history
from historical_backtest import decode, asof_market
from research_model_comparison import compare_fixed_models

SOURCE = Path(__file__).resolve().parents[1] / "research_samples" / "btc_cde_3d_20261231_1800_utc.json"


class MarketOnlyResearchFixtureTests(unittest.TestCase):
    def test_exact_research_execution_window_has_no_fabricated_candles(self):
        payload = load_history(SOURCE)
        frames = decode(payload)
        end = int(datetime.fromisoformat(payload["as_of_utc"]).timestamp())
        window_start = end - 3 * 86400
        bars = [b for b in frames["15m"] if window_start <= b.start < end]
        self.assertEqual(len(bars), 288)
        self.assertEqual([b.start for b in bars],
                         list(range(window_start, end, 900)))
        self.assertTrue(all(b.start + 900 <= end for b in bars))

    def test_first_historical_decision_has_contiguous_real_warmup(self):
        payload = load_history(SOURCE)
        frames = decode(payload)
        end = int(datetime.fromisoformat(payload["as_of_utc"]).timestamp())
        first_close = end - 3 * 86400 + 900
        market = asof_market(frames, first_close)
        self.assertTrue(market["data_usable_for_research"])
        for tf in ("15m","1h","4h","1d"):
            self.assertGreaterEqual(market["timeframes"][tf]["quality"]["latest_contiguous_count"],51)

    def test_fixture_does_not_grant_live_authority_or_select_challenger(self):
        report = compare_fixed_models(load_history(SOURCE))
        self.assertFalse(report["trade_authorized"])
        self.assertIsNone(report["automatically_selected_model"])
        self.assertEqual([x["candidate"] for x in report["studies"]],
                         ["deployed_strict_trend", "challenger_pullback_reclaim"])


if __name__ == "__main__":
    unittest.main()
