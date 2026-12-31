"""Record the latest finalized BTC CDE hourly funding rate, READ ONLY.

Only GET product is called; no trading or private account data. The saved
funding journal is NOT a complete historical funding series.
"""
from __future__ import annotations
from read_only_btc_client import read_only_btc
import argparse
import json
import sys
from pathlib import Path
from coinbase_probe import normalize
from final_funding_journal import record_final_funding, read_history, funding_summary, PRODUCT


def collect_latest(client, path: Path) -> dict:
    response = normalize(client.get_product(PRODUCT))
    result = record_final_funding(path, response)
    return {"mode": "READ_ONLY_FINAL_FUNDING_SAMPLE",
            "event": result, "history": funding_summary(read_history(path))}


def main() -> int:
    p = argparse.ArgumentParser(description="Read-only last-final CDE BTC funding sample")
    p.add_argument("--key-file", type=Path, required=True,
                   help="External local view-only Coinbase key, never commit it")
    p.add_argument("--journal", type=Path, default=Path("runtime/btc_final_funding.json"))
    args = p.parse_args()
    if not args.key_file.is_file():
        p.error("Local read-only key file not found")
    try:
        from coinbase.rest import RESTClient
        client = read_only_btc(RESTClient(key_file=str(args.key_file), timeout=20))
        print(json.dumps(collect_latest(client, args.journal), indent=2))
        return 0
    except Exception as error:
        print(f"Read-only final funding collection blocked ({type(error).__name__}). No orders sent.",
              file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
