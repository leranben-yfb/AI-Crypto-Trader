"""Offline historical BTC research gate diagnosis using existing saved OHLC."""
import argparse
import json
from pathlib import Path

from historical_data import load_history
from historical_gate_study import gate_study


def main():
    p = argparse.ArgumentParser(description="Offline existing BTC signal rule funnel")
    p.add_argument("--history-file", type=Path,
                   default=Path("runtime/btc_futures_history.json"))
    p.add_argument("--holdout-fraction", default="0.30")
    args = p.parse_args()
    print(json.dumps(gate_study(load_history(args.history_file),
              holdout_fraction=args.holdout_fraction), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
