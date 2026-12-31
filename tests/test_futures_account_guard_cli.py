"""Check account guard uses only Coinbase read endpoint and never sends orders."""
import unittest
from unittest.mock import Mock

from run_futures_account_guard import inspect_account


class AccountGuardCliTests(unittest.TestCase):
    def test_unavailable_margin_windows_fail_closed(self):
        client = Mock()
        client.get_futures_balance_summary.return_value = {
            "balance_summary": {
                "available_margin": {"currency": "USD", "value": "0.01"},
                "futures_buying_power": {"currency": "USD", "value": "0.01"},
                "initial_margin": {"currency": "USD", "value": "0"},
                "liquidation_buffer_amount": {"currency": "USD", "value": "0.01"},
                "intraday_margin_window_measure": {},
                "overnight_margin_window_measure": {},
                "liquidation_buffer_percentage": "1000"
            }
        }
        report = inspect_account(client)
        self.assertEqual(report["status"], "BLOCKED_INSUFFICIENT_OR_UNKNOWN")
        self.assertFalse(report["trade_authorized"])
        client.get_futures_balance_summary.assert_called_once_with()
        client.create_order.assert_not_called()
        client.market_order_buy.assert_not_called()

    def test_missing_summary_blocks(self):
        client = Mock()
        client.get_futures_balance_summary.return_value = {"balance_summary": None}
        report = inspect_account(client)
        self.assertEqual(report["status"], "UNAVAILABLE")

    def test_direct_unwrapped_summary_supported(self):
        client = Mock()
        client.get_futures_balance_summary.return_value = {
            "futures_buying_power": {"currency": "USD", "value": "0"},
            "available_margin": {"currency": "USD", "value": "0"}
        }
        report = inspect_account(client)
        self.assertEqual(report["status"], "BLOCKED_INSUFFICIENT_OR_UNKNOWN")


if __name__ == "__main__":
    unittest.main()
