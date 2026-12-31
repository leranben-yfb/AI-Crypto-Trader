"""Read-only Coinbase shadow research: one journaled scan, no orders.

Execute manually or via a periodic scheduler. The journal is local and the
same completed 15-minute candle is never recorded twice.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description="Read-only, one-shot BTC shadow scan")
    parser.add_argument("--key-file", required=True, type=Path,
                        help="Local Coinbase read-only key JSON; keep outside the repo")
    parser.add_argument("--journal", default=Path("runtime/shadow_decisions.json"), type=Path)
    args = parser.parse_args()
    if not args.key_file.is_file():
        parser.error("API key file does not exist")
    try:
        from coinbase.rest import RESTClient
        from crypto_market import market_snapshot
        from shadow_journal import record_snapshot
        client = RESTClient(key_file=str(args.key_file), timeout=15)
        output = record_snapshot(args.journal, market_snapshot(client))
        print(json.dumps(output, indent=2))
        return 0
    except FileExistsError:
        print("Shadow scan blocked: lock file already exists. Do not delete while running.", file=sys.stderr)
    except Exception as error:
        # Never dump SDK exception text (could include identifiers / private fields).
        print(f"Shadow scan failed ({type(error).__name__}). No orders submitted.", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
