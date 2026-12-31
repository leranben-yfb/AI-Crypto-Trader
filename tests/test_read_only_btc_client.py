"""Research client must not expose Coinbase order or transfer calls."""
import unittest
from unittest.mock import Mock, patch

from crypto_market import PRODUCT_ID
from read_only_btc_client import ReadOnlyBtcMarketClient, read_only_btc


class ReadOnlyClientTests(unittest.TestCase):
    def test_only_market_read_methods_are_exposed(self):
        original = Mock()
        restricted = read_only_btc(original)
        for name in ("create_order", "cancel_orders", "place_order",
                     "get_futures_balance_summary", "transfer_funds", "list_orders"):
            with self.subTest(method=name), self.assertRaises(AttributeError):
                getattr(restricted, name)

    def test_get_candles_uses_exact_approved_product_and_fields(self):
        original = Mock()
        original.get_candles.return_value = {"candles": []}
        restricted = read_only_btc(original)
        result = restricted.get_candles(
            product_id=PRODUCT_ID, start="900", end="1800",
            granularity="FIFTEEN_MINUTE", limit=100)
        self.assertEqual(result, {"candles": []})
        original.get_candles.assert_called_once_with(
            product_id=PRODUCT_ID, start="900", end="1800",
            granularity="FIFTEEN_MINUTE", limit=100)

    def test_rejects_unrelated_market_access(self):
        original = Mock()
        restricted = read_only_btc(original)
        with self.assertRaisesRegex(ValueError, "restricted"):
            restricted.get_product("BTC-USD")
        with self.assertRaisesRegex(ValueError, "restricted"):
            restricted.get_candles(product_id="BTC-USD",start="0",end="900",
                                    granularity="FIFTEEN_MINUTE",limit=100)
        original.get_product.assert_not_called()
        original.get_candles.assert_not_called()

    def test_get_product_is_read_only_and_restricted(self):
        original = Mock()
        original.get_product.return_value = {"product_id": PRODUCT_ID}
        result = read_only_btc(original).get_product(PRODUCT_ID)
        self.assertEqual(result["product_id"], PRODUCT_ID)
        original.get_product.assert_called_once_with(PRODUCT_ID)

    def test_double_wrap_is_idempotent_via_helper(self):
        restricted = read_only_btc(Mock())
        self.assertIs(read_only_btc(restricted), restricted)
        with self.assertRaises(ValueError):
            ReadOnlyBtcMarketClient(restricted)

    def test_foreground_session_passes_restricted_client_to_both_collectors(self):
        from run_research_session import run_research_session
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            result_paper={"research_scan":{"action":"FLAT","status":"RECORDED"},
                "historical_candles_processed_this_run":0,
                "ledger":{"simulator":{"equity_usd":"10000","has_position":False}},
                "new_fill_events":[]}
            result_funding={"event":{"status":"ALREADY_RECORDED",
                 "observation":{"funding_time_utc":"2026-12-31T18:00:00+00:00"}},
                 "history":{"observed_final_hours":1,
                            "unobserved_hourly_intervals_between_records":0}}
            with patch("run_research_session.synchronize_once",return_value=result_paper) as p, \
                 patch("run_research_session.collect_latest",return_value=result_funding) as f:
                run_research_session(Mock(), max_cycles=1,
                    heartbeat_path=root/"hb.json",funding_path=root/"fund.json",
                    emit=lambda *a,**kw: None)
            candidate=p.call_args.args[0]
            self.assertIsInstance(candidate,ReadOnlyBtcMarketClient)
            self.assertIs(candidate,f.call_args.args[0])
            with self.assertRaises(AttributeError):
                getattr(candidate,"create_order")


if __name__ == "__main__":
    unittest.main()
