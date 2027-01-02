"""Command-line research snapshot. GET-only; does not transmit orders."""
import argparse
import json
import sys
from pathlib import Path

from crypto_market import PRODUCT_ID, market_snapshot


def main():
    parser = argparse.ArgumentParser(description="Read-only Coinbase BTC futures market snapshot")
    parser.add_argument("--key-file", required=True, type=Path,
                        help="Local Coinbase CDP JSON credentials path; do not upload")
    parser.add_argument("--product", default=PRODUCT_ID)
    args = parser.parse_args()
    if not args.key_file.is_file():
        parser.error("Local key file not found")
    from coinbase.rest import RESTClient
    try:
        client = RESTClient(key_file=str(args.key_file), timeout=15)
        print(json.dumps(market_snapshot(client, product_id=args.product), indent=2))
        return 0
    except Exception as exc:
        print(f"Read-only snapshot failed ({type(exc).__name__}); check contract candles/SDK connectivity. No orders sent.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
