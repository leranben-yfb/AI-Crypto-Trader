"""Use recorded offline BTC archive for a longer fixed-rule backtest.

This file never updates the market archive, paper SQLite account, credentials
or Coinbase positions. An incomplete historical window fails closed.
"""
import argparse
import json
from pathlib import Path

from historical_backtest import run_backtest
from market_archive_export import archive_history
from strategy_robustness import robustness_report
from research_model_comparison import compare_fixed_models


def main():
    p=argparse.ArgumentParser(description="Research-only BTC archive replay")
    p.add_argument("--archive",type=Path,default=Path("runtime/btc_market_archive.sqlite"))
    p.add_argument("--days",type=int,default=7)
    p.add_argument("--equity",default="10000")
    p.add_argument("--as-of-utc",default=None)
    options=p.add_mutually_exclusive_group()
    options.add_argument("--include-cost-stress",action="store_true")
    options.add_argument("--compare-candidates",action="store_true")
    a=p.parse_args()
    history=archive_history(a.archive,research_days=a.days,as_of_utc=a.as_of_utc)
    if a.compare_candidates:
        result=compare_fixed_models(history,starting_equity=a.equity)
    elif a.include_cost_stress:
        result=robustness_report(history,starting_equity=a.equity)
    else:
        result=run_backtest(history,starting_equity=a.equity)
    if not (a.include_cost_stress or a.compare_candidates):
        result={key:value for key,value in result.items() if key not in ("journal","equity_curve")}
    print(json.dumps(result,indent=2))
    return 0


if __name__=="__main__":
    raise SystemExit(main())
