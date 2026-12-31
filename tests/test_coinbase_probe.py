import unittest
from unittest.mock import Mock
from coinbase_probe import normalize, public_probe, private_probe


class ProbeTests(unittest.TestCase):
    def test_normalize_dict(self):
        self.assertEqual(normalize({"ok": True}), {"ok": True})

    def test_public_uses_read_only_method(self):
        client = Mock()
        client.get_public_product.return_value = {"product": {"product_id": "BTC-USD", "price": "100000"}}
        result = public_probe(client)
        self.assertEqual(result["spot_reference"]["product_id"], "BTC-USD")
        client.get_public_product.assert_called_once_with("BTC-USD")

    def test_private_reads_futures_without_orders(self):
        client = Mock()
        client.get_futures_balance_summary.return_value = {"balance_summary": {}}
        client.list_futures_positions.return_value = {"positions": []}
        client.get_products.return_value = {"products": [
            {"product_id": "BTC-PERP", "product_type": "FUTURE"},
            {"product_id": "ETH-PERP", "product_type": "FUTURE"}]}
        result = private_probe(client)
        client.get_products.assert_called_once_with(
            product_type="FUTURE", get_tradability_status=True, limit=100
        )
        self.assertEqual(result["open_position_count"], 0)
        self.assertEqual(len(result["btc_futures_candidates"]), 1)
        self.assertFalse(client.create_order.called)
        self.assertFalse(client.market_order.called)

    def test_private_read_only_does_not_expose_balances(self):
        client = Mock()
        client.get_futures_balance_summary.return_value = {"secret_balance": "100000"}
        client.list_futures_positions.return_value = {"positions": [{"product_id": "BTC-PERP"}]}
        client.get_products.return_value = {"products": []}
        out = private_probe(client)
        self.assertNotIn("100000", str(out))


if __name__ == "__main__":
    unittest.main()
