"""One-shot OFFLINE replay of observed shadow signals against read-only candles.

Use --history-file to avoid network, or --key-file to collect fresh BTC futures
candles via GET-only Coinbase requests. Never submits orders or transfers.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from historical_data import collect_history, load_history, save_history
from shadow_journal import load_journal
from shadow_paper_replay import replay_observed_signals


def main():
    parser = argparse.ArgumentParser(description="Observed-signal BTC paper replay (NO ORDERS)")
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--history-file", type=Path,
                        help="Already saved local BTC market history JSON")
    source.add_argument("--key-file", type=Path,
                        help="Local Coinbase READ-ONLY CDP key JSON; GET candles only")
    parser.add_argument("--journal", type=Path,
                        default=Path("runtime/shadow_decisions.json"))
    parser.add_argument("--days", type=int, default=2,
                        help="Fresh candle collection window, 1 to 21 days")
    parser.add_argument("--equity", default="10000",
                        help="Hypothetical starting paper equity")
    parser.add_argument("--output", type=Path,
                        default=Path("runtime/shadow_paper_report.json"))
    args = parser.parse_args()
    try:
        if args.key_file:
            if not args.key_file.is_file():
                parser.error("Coinbase read-only key file does not exist")
            from coinbase.rest import RESTClient
            client = RESTClient(key_file=str(args.key_file), timeout=20)
            now = int(datetime.now(timezone.utc).timestamp())
            history = collect_history(client, as_of=now, days=args.days)
            save_history(history, Path("runtime/shadow_recent_history.json"))
        else:
            history = load_history(args.history_file)
        result = replay_observed_signals(history, load_journal(args.journal),
                                         starting_equity=args.equity)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, indent=2), encoding="utf-8")
        print(json.dumps({k: v for k, v in result.items() if k != "events"}, indent=2))
        print("Paper replay journal:", args.output)
        return 0
    except Exception as exc:
        # Keep private account data, credentials and raw API exception bodies out.
        print(f"Offline paper replay failed ({type(exc).__name__}). No orders sent.",
              file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
