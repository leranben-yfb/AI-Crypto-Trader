"""One-shot, read-only BTC futures setup research; never sends orders."""
import argparse
import json
import sys
from pathlib import Path
from coinbase.rest import RESTClient
from crypto_market import market_snapshot
from research_signals import evaluate


def main():
    parser = argparse.ArgumentParser(description="BTC read-only signal research")
    parser.add_argument("--key-file", type=Path, required=True)
    parser.add_argument("--equity", default=None,
                        help="Optional hypothetical USD account equity, not read from Coinbase")
    args = parser.parse_args()
    if not args.key_file.is_file():
        parser.error("Credentials file not found")
    try:
        client = RESTClient(key_file=str(args.key_file), timeout=15)
        market = market_snapshot(client)
        result = {"market": {
            "product_id": market["product_id"],
            "data_usable_for_research": market["data_usable_for_research"],
            "timeframes": {tf: {"quality": x["quality"], "metrics": x["metrics"]}
                           for tf, x in market["timeframes"].items()}},
            "candidate": evaluate(market, equity=args.equity)}
        print(json.dumps(result, indent=2))
        return 0
    except Exception as exc:
        print(f"Research scan failed ({type(exc).__name__}). No orders sent.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
