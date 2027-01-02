"""Read-only diagnostic for Coinbase Advanced US futures.

This module deliberately contains no order-creation, cancellation, or transfer methods.
Run without keys for public BTC-USD data; pass a CDP key JSON file to test private
CFM endpoints. Do not commit or upload credential files or command output.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def normalize(response):
    """Handle SDK object models and plain dicts without making additional calls."""
    if isinstance(response, dict):
        return response
    if hasattr(response, "to_dict"):
        return response.to_dict()
    if hasattr(response, "model_dump"):
        return response.model_dump()
    raise TypeError("Unexpected Coinbase SDK response type")


def safe_product(product):
    """Select market fields; never print or persist the complete API response."""
    keys = ("product_id", "product_type", "display_name", "status",
            "trading_disabled", "is_disabled", "view_only", "base_increment",
            "quote_increment", "base_min_size", "base_max_size",
            "price", "contract_expiry_type", "future_product_details")
    return {key: product.get(key) for key in keys if key in product}


def public_probe(client):
    product = normalize(client.get_public_product("BTC-USD"))
    return {"spot_reference": safe_product(product.get("product", product))}


def private_probe(client):
    # These operations are GET-only. This does NOT verify order-entry permission.
    account = normalize(client.get_futures_balance_summary())
    positions = normalize(client.list_futures_positions())
    # Coinbase FUTURE products do not accept futures_underlying_type="CRYPTO".
    # Retrieve the catalog and select BTC contracts locally instead.
    response = normalize(client.get_products(
        product_type="FUTURE", get_tradability_status=True, limit=100
    ))
    products = response.get("products") or []
    btc = [safe_product(p) for p in products
           if "BTC" in str(p.get("product_id", "")).upper()
           or "BITCOIN" in str(p.get("display_name", "")).upper()
           or str((p.get("future_product_details") or {}).get("contract_code", "")).upper()
              in {"BIT", "BIP"}]
    # The list endpoint may return no CFM contracts for a view-only account.
    # Inspect one known CDE BTC product directly to separate list filtering
    # from individual product visibility; no order endpoints are used.
    specific_contract = "BIP-20DEC30-CDE"
    try:
        single = normalize(client.get_product(specific_contract))
        product = single.get("product", single)
        specific = {"status": "OK", "product": safe_product(product)}
    except Exception as exc:
        # Avoid raw API errors, which may contain request/account details.
        specific = {"status": "UNAVAILABLE", "error_type": type(exc).__name__}
    # Summarize rather than print balances, private positions or account IDs.
    return {
        "cfm_balance_endpoint": "OK",
        "cfm_balance_fields": sorted(account.keys()),
        "cfm_positions_endpoint": "OK",
        "open_position_count": len(positions.get("positions") or []),
        "futures_catalog_endpoint": "OK",
        "futures_catalog_total_returned": len(products),
        "btc_futures_candidates": btc,
        "known_btc_perp_lookup": specific,
        "note": "Read-only success is NOT proof of account eligibility for a specific product, order permission, or safe live execution."
    }


def run(key_file=None):
    try:
        from coinbase.rest import RESTClient
    except ImportError as exc:
        raise RuntimeError("Install requirements first: pip install -r requirements.txt") from exc

    client = RESTClient(key_file=str(key_file), timeout=15) if key_file else RESTClient(timeout=15)
    result = {"mode": "READ_ONLY", "public": public_probe(client)}
    if key_file:
        result["private"] = private_probe(client)
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description="Coinbase read-only connectivity probe; NEVER sends orders.")
    parser.add_argument("--key-file", type=Path, default=None,
                        help="Local CDP key JSON file; never commit this file or paste it into chat.")
    args = parser.parse_args(argv)
    if args.key_file is not None and not args.key_file.is_file():
        parser.error("Key file does not exist")
    try:
        print(json.dumps(run(args.key_file), indent=2, default=str))
    except Exception as exc:
        # Avoid dumping raw API errors/credential contents into logs.
        print(f"Probe failed ({type(exc).__name__}). Check SDK, credentials, account permissions and network.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
