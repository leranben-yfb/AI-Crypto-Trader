"""Compare two FIXED historical BTC research hypotheses, offline only."""
import argparse
import json
from pathlib import Path

from historical_data import load_history
from research_model_comparison import compare_fixed_models


def main():
    p=argparse.ArgumentParser(description="BTC offline fixed-model hypothesis comparison")
    p.add_argument("--history-file",type=Path,
                   default=Path("runtime/btc_futures_history.json"))
    p.add_argument("--equity",default="10000")
    p.add_argument("--later-fraction",default="0.30")
    a=p.parse_args()
    print(json.dumps(compare_fixed_models(load_history(a.history_file),
                                           starting_equity=a.equity,
                                           later_fraction=a.later_fraction),indent=2))
    return 0


if __name__=="__main__":
    raise SystemExit(main())
