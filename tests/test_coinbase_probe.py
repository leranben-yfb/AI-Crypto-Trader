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
        client.get_product.return_value = {
            "product_id": "BIP-20DEC30-CDE", "product_type": "FUTURE"
        }
        result = private_probe(client)
        client.get_products.assert_called_once_with(
            product_type="FUTURE", get_tradability_status=True, limit=100
        )
        self.assertEqual(result["open_position_count"], 0)
        self.assertEqual(len(result["btc_futures_candidates"]), 1)
        self.assertEqual(result["known_btc_perp_lookup"]["status"], "OK")
        client.get_product.assert_called_once_with("BIP-20DEC30-CDE")
        self.assertFalse(client.create_order.called)
        self.assertFalse(client.market_order.called)

    def test_empty_catalog_still_checks_known_contract(self):
        client = Mock()
        client.get_futures_balance_summary.return_value = {"balance_summary": {}}
        client.list_futures_positions.return_value = {"positions": []}
        client.get_products.return_value = {"products": []}
        client.get_product.return_value = {
            "product_id": "BIP-20DEC30-CDE", "product_type": "FUTURE",
            "future_product_details": {"contract_size": "0.01"}
        }
        result = private_probe(client)
        self.assertEqual(result["futures_catalog_total_returned"], 0)
        self.assertEqual(result["known_btc_perp_lookup"]["status"], "OK")
        self.assertEqual(result["known_btc_perp_lookup"]["product"]["product_id"], "BIP-20DEC30-CDE")

    def test_private_read_only_does_not_expose_balances(self):
        client = Mock()
        client.get_futures_balance_summary.return_value = {"secret_balance": "100000"}
        client.list_futures_positions.return_value = {"positions": [{"product_id": "BTC-PERP"}]}
        client.get_products.return_value = {"products": []}
        out = private_probe(client)
        self.assertNotIn("100000", str(out))


if __name__ == "__main__":
    unittest.main()
