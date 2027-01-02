"""Run independent daily folds on offline stored BTC futures history only."""
import argparse
import json
from pathlib import Path

from daily_folds import daily_folds
from historical_data import load_history


def main():
    parser = argparse.ArgumentParser(description="Offline BTC independent daily-fold diagnostics")
    parser.add_argument("--history-file", type=Path, default=Path("runtime/btc_futures_history.json"))
    parser.add_argument("--equity", default="10000", help="Hypothetical equity reset independently each day")
    parser.add_argument("--output", type=Path, default=Path("runtime/daily_folds.json"))
    args = parser.parse_args()
    result = daily_folds(load_history(args.history_file), starting_equity=args.equity)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
