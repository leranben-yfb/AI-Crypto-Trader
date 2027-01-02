import unittest
from decimal import Decimal
from unittest.mock import Mock

from crypto_market import (Bar, aggregate_four_hour, fetch_candles, normalize_bars,
                           metrics, quality, market_snapshot, missing_intervals,
                           latest_contiguous_bars)
from crypto_risk import size_contracts

NOW = 200 * 86400


def row(ts, close=100):
    return dict(start=str(ts), open=str(close), high=str(close+3),
                low=str(close-3), close=str(close+1), volume="100")


class MarketTests(unittest.TestCase):
    def test_incomplete_is_removed_and_sorted(self):
        vals = normalize_bars({"candles": [row(900*9), row(900*7), row(900*8)]}, 900, now=900*9+30)
        self.assertEqual([v.start for v in vals], [6300, 7200])

    def test_conflicting_duplicate_rejected(self):
        with self.assertRaises(ValueError):
            normalize_bars({"candles": [row(0), row(0, 101)]}, 900, now=4000)

    def test_bad_ohlc_rejected(self):
        with self.assertRaises(ValueError):
            normalize_bars({"candles": [{**row(0), "high": "10"}]}, 900, now=900)

    def test_four_hour_drops_missing_hour(self):
        hours = [Bar(k*3600, Decimal('100'), Decimal('105'), Decimal('99'), Decimal('102'), Decimal('1'))
                 for k in [0, 1, 2, 3, 4, 6, 7]]
        bars = aggregate_four_hour(hours)
        self.assertEqual(len(bars), 1)
        self.assertEqual(bars[0].volume, Decimal('4'))

    def test_gap_fails_closed(self):
        bars = normalize_bars({"candles": [row(0), row(1800)]}, 900, now=2700)
        self.assertEqual(quality(bars, 900, now=2700, min_count=2)['reason'], 'insufficient_contiguous_history')

    def test_gap_identifies_exact_utc_start(self):
        bars = normalize_bars({"candles": [row(0), row(1800)]}, 900, now=2700)
        info = quality(bars, 900, now=2700, min_count=2)
        self.assertEqual(info["missing_intervals_utc"][0]["first_missing_start_utc"],
                         "1970-01-01T00:15:00+00:00")
        self.assertEqual(info["latest_contiguous_count"], 1)

    def test_technical_history_cannot_bridge_gap(self):
        bars = normalize_bars({"candles": [row(k*3600) for k in list(range(60)) + [61,62,63]]},
                              3600, now=64*3600)
        recent = latest_contiguous_bars(bars, 3600)
        self.assertEqual(len(recent), 3)
        self.assertEqual(metrics(recent)["status"], "INSUFFICIENT_HISTORY")
        self.assertEqual(missing_intervals(bars, 3600)[0]["missing_count"], 1)

    def test_stale_fails_closed(self):
        bars = normalize_bars({"candles": [row(0), row(900)]}, 900, now=9000)
        self.assertFalse(quality(bars, 900, now=9000, min_count=2)['ok'])

    def test_sdk_get_candles_read_only(self):
        client = Mock()
        client.get_candles.return_value = {"candles": [row(0)]}
        fetch_candles(client, 'BIP-20DEC30-CDE', '1h', now=3600*201, count=60)
        client.get_candles.assert_called_once()
        self.assertEqual(client.get_candles.call_args.kwargs['granularity'], 'ONE_HOUR')
        self.assertFalse(client.create_order.called)

    def test_recent_contiguous_data_can_be_usable_with_older_gap(self):
        bars = normalize_bars({"candles": [row(k*3600) for k in
                               list(range(60)) + list(range(61, 122))]},
                              3600, now=122*3600)
        q = quality(bars, 3600, now=122*3600, min_count=51)
        self.assertTrue(q['ok'])
        self.assertTrue(q['history_has_gaps'])
        self.assertEqual(q['reason'], 'recent_contiguous_history_ok_historical_gaps')

    def test_native_four_hour_sdk(self):
        client = Mock()
        client.get_candles.return_value = {"candles": [row(0)]}
        fetch_candles(client, 'BIP-20DEC30-CDE', '4h', now=14400*201, count=60)
        self.assertEqual(client.get_candles.call_args.kwargs['granularity'], 'FOUR_HOUR')

    def test_research_snapshot_no_orders(self):
        client = Mock()
        def history(**kwargs):
            step = {'FIFTEEN_MINUTE': 900, 'ONE_HOUR': 3600, 'FOUR_HOUR': 14400, 'ONE_DAY': 86400}[kwargs['granularity']]
            end = int(kwargs['end'])
            return {'candles': [row(end - step*k, close=100 + (210-k)//3)
                                for k in range(1, int(kwargs["limit"])+1)]}
        client.get_candles.side_effect = history
        result = market_snapshot(client, now=NOW)
        self.assertTrue(result['data_usable_for_research'])
        self.assertIn('4h', result['timeframes'])
        self.assertFalse(client.create_order.called)

    def test_contract_sizing_is_bounded(self):
        r = size_contracts(equity='10000', entry='50000', stop='49000', max_notional_fraction='0.10')
        self.assertEqual(r['contracts'], 2)
        self.assertEqual(r['estimated_stop_risk_usd'], '20.00')

    def test_tiny_account_rejects_contract(self):
        r = size_contracts(equity='100', entry='50000', stop='49000')
        self.assertEqual(r['contracts'], 0)
        self.assertFalse(r['can_size'])

    def test_invalid_stop(self):
        with self.assertRaises(ValueError):
            size_contracts(equity='1000', entry='50000', stop='50000')


if __name__ == '__main__':
    unittest.main()
