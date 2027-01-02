"""Retrospective BTC historical paper P&L by chronological segments. Offline only."""
import argparse
import json
from pathlib import Path

from historical_data import load_history
from temporal_performance import chronological_performance


def main():
    p = argparse.ArgumentParser(description="BTC continuous retrospective temporal paper attribution")
    p.add_argument("--history-file", type=Path, default=Path("runtime/btc_futures_history.json"))
    p.add_argument("--equity", default="10000")
    p.add_argument("--later-fraction", default="0.30")
    p.add_argument("--fee-rate", default="0.001")
    p.add_argument("--slippage-bps", default="5")
    args = p.parse_args()
    output = chronological_performance(
        load_history(args.history_file), starting_equity=args.equity,
        fee_rate=args.fee_rate, slippage_bps=args.slippage_bps,
        later_fraction=args.later_fraction)
    print(json.dumps(output, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
