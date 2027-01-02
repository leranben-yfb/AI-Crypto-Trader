"""Offline daily P&L from ONE uninterrupted historical paper replay.

Does not use Coinbase credentials, submit orders or connect to exchange.
"""
import argparse
import json
from pathlib import Path

from continuous_days import continuous_days
from historical_data import load_history


def main():
    parser = argparse.ArgumentParser(description="BTC continuous offline paper daily P&L")
    parser.add_argument("--history-file", type=Path, default=Path("runtime/btc_futures_history.json"))
    parser.add_argument("--equity", default="10000", help="Hypothetical starting paper equity USD")
    parser.add_argument("--output", type=Path, default=Path("runtime/continuous_days.json"))
    args = parser.parse_args()
    result = continuous_days(load_history(args.history_file), starting_equity=args.equity)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
