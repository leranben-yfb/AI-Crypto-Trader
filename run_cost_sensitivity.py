"""Runs an offline sensitivity review against previously stored candle history.

No Coinbase SDK, network, credentials, order entry or trading permissions.
"""
import argparse
import json
from pathlib import Path

from cost_sensitivity import cost_sensitivity
from historical_data import load_history


def main():
    p = argparse.ArgumentParser(description="BTC offline backtest cost sensitivity")
    p.add_argument("--history-file", type=Path,
                   default=Path("runtime/btc_futures_history.json"))
    p.add_argument("--equity", default="10000",
                   help="Hypothetical starting paper equity, not live account funds")
    p.add_argument("--output", type=Path,
                   default=Path("runtime/cost_sensitivity.json"))
    args = p.parse_args()
    data = load_history(args.history_file)
    result = cost_sensitivity(data, starting_equity=args.equity)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
