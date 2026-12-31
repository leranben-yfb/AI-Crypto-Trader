"""One completed, read-only BTC scan and durable paper-ledger catch-up.

This is a foreground one-shot command, not a Windows service. All broker
calls are GET-only market/account research implemented in existing modules.
It NEVER creates Coinbase orders.
"""
from __future__ import annotations
from read_only_btc_client import read_only_btc

import argparse
import json
import sys
from pathlib import Path

from paper_sync import synchronize_once


def main() -> int:
    parser = argparse.ArgumentParser(description="Read-only BTC research + local paper sync")
    parser.add_argument("--key-file", type=Path, required=True,
                        help="Read-only local CDP JSON path; never copy into repo")
    parser.add_argument("--days", type=int, default=2,
                        help="Completed market data catch-up window (1..7 days)")
    parser.add_argument("--equity", default="10000",
                        help="Hypothetical initial paper equity; existing ledger cannot reset")
    parser.add_argument("--journal", type=Path, default=Path("runtime/shadow_decisions.json"))
    parser.add_argument("--ledger", type=Path, default=Path("runtime/paper_account.sqlite"))
    parser.add_argument("--history", type=Path, default=Path("runtime/paper_sync_latest_history.json"))
    parser.add_argument("--output", type=Path, default=Path("runtime/paper_sync_result.json"))
    args = parser.parse_args()
    if not args.key_file.is_file():
        parser.error("Local read-only CDP JSON not found")
    try:
        from coinbase.rest import RESTClient
        client = read_only_btc(RESTClient(key_file=str(args.key_file), timeout=20))
        result = synchronize_once(client, keyless_journal=args.journal,
                                  ledger_path=args.ledger, history_path=args.history,
                                  lookback_days=args.days, paper_equity=args.equity)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, indent=2), encoding="utf-8")
        print(json.dumps(result, indent=2))
        return 0
    except FileExistsError:
        print("Paper sync blocked by existing lock; do not run concurrent monitor/sync.", file=sys.stderr)
    except Exception as exc:
        # Avoid raw SDK errors that might print API credentials or identifiers.
        print(f"Paper sync failed closed: {type(exc).__name__}. No Coinbase orders.",
              file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
