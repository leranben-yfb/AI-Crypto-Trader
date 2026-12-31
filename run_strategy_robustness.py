"""Offline, unchanged-model BTC futures cost/concentration research."""
import argparse
import json
from pathlib import Path

from historical_data import load_history
from strategy_robustness import robustness_report


def main():
    parser=argparse.ArgumentParser(description="BTC offline cost and trade concentration research")
    parser.add_argument("--history-file",type=Path,default=Path("runtime/btc_futures_history.json"))
    parser.add_argument("--equity",default="10000")
    args=parser.parse_args()
    print(json.dumps(robustness_report(load_history(args.history_file),
                                       starting_equity=args.equity),indent=2))
    return 0


if __name__=="__main__":
    raise SystemExit(main())
