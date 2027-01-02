"""All futures-account diagnostic outputs are NON-TRADE-AUTHORIZING."""
import unittest
from copy import deepcopy

from futures_account_guard import assess_futures_account


def money(amount):
    return {"currency": "USD", "value": str(amount)}


def account():
    return {
        "available_margin": money("1000"),
        "futures_buying_power": money("1000"),
        "initial_margin": money("50"),
        "liquidation_buffer_amount": money("250"),
        "liquidation_buffer_percentage": "1000",
        "intraday_margin_window_measure": {
            "margin_window_type": "FCM_MARGIN_WINDOW_TYPE_INTRADAY",
            "margin_level": "MARGIN_LEVEL_TYPE_BASE",
            "maintenance_margin": "25",
            "initial_margin": "50",
            "liquidation_buffer": "250"
        },
        "overnight_margin_window_measure": {
            "margin_window_type": "FCM_MARGIN_WINDOW_TYPE_OVERNIGHT",
            "margin_level": "MARGIN_LEVEL_TYPE_BASE",
            "maintenance_margin": "35",
            "initial_margin": "100",
            "liquidation_buffer": "200"
        }
    }


class FuturesAccountGuardTests(unittest.TestCase):
    def test_missing_summary_never_approves_trading(self):
        result = assess_futures_account(None)
        self.assertEqual(result["status"], "UNAVAILABLE")
        self.assertIs(result["trade_authorized"], False)

    def test_small_available_margin_blocks_even_with_high_percentage(self):
        data = account()
        data["available_margin"] = money("0.01")
        data["futures_buying_power"] = money("0.01")
        data["liquidation_buffer_amount"] = money("0.01")
        result = assess_futures_account(data)
        self.assertEqual(result["status"], "BLOCKED_INSUFFICIENT_OR_UNKNOWN")
        self.assertFalse(result["trade_authorized"])
        self.assertIn("Liquidation buffer amount near zero; percentage ignored", result["reasons"])

    def test_empty_margin_windows_are_unknown(self):
        data = account()
        data["intraday_margin_window_measure"] = {}
        data["overnight_margin_window_measure"] = {}
        result = assess_futures_account(data)
        self.assertEqual(result["status"], "UNVERIFIED")
        self.assertEqual(result["window_states"], {"intraday": "UNKNOWN", "overnight": "UNKNOWN"})

    def test_warning_and_danger_escalate(self):
        for level in ("MARGIN_LEVEL_TYPE_WARNING", "MARGIN_LEVEL_TYPE_DANGER",
                      "MARGIN_LEVEL_TYPE_LIQUIDATION"):
            with self.subTest(level=level):
                data = account()
                data["overnight_margin_window_measure"]["margin_level"] = level
                result = assess_futures_account(data)
                self.assertEqual(result["status"], "RISK_WARNING")
                self.assertFalse(result["trade_authorized"])

    def test_valid_reference_fields_still_no_trade_authorization(self):
        result = assess_futures_account(account())
        self.assertEqual(result["status"], "REFERENCE_FIELDS_PRESENT_NOT_AUTHORIZED")
        self.assertFalse(result["trade_authorized"])

    def test_bad_currency_or_amounts_are_unknown(self):
        for field, replacement in (
            ("available_margin", {"currency": "EUR", "value": "500"}),
            ("available_margin", money("NaN")),
            ("available_margin", money("-1")),
            ("available_margin", {"currency": "USD"}),
        ):
            with self.subTest(field=field, replacement=replacement):
                data = account()
                data[field] = replacement
                result = assess_futures_account(data)
                self.assertEqual(result["status"], "BLOCKED_INSUFFICIENT_OR_UNKNOWN")
                self.assertFalse(result["trade_authorized"])

    def test_bad_minimum_is_rejected(self):
        with self.assertRaises(ValueError):
            assess_futures_account(account(), minimum_reference_collateral="-1")

    def test_missing_maintenance_fields_never_claims_full_reference(self):
        data = account()
        del data["intraday_margin_window_measure"]["maintenance_margin"]
        result = assess_futures_account(data)
        self.assertEqual(result["status"], "UNVERIFIED")
        self.assertEqual(result["window_states"]["intraday"], "UNKNOWN")


if __name__ == "__main__":
    unittest.main()
