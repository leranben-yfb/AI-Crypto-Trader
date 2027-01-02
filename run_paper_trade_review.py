"""Read-only local BTC paper-trade entry/exit detail, no broker connection."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from paper_trade_review import review_forward_trades


def main():
    parser=argparse.ArgumentParser(description="ELMS simulated BTC trade entry/exit report, offline")
    parser.add_argument("--ledger",type=Path,default=Path("runtime/paper_account.sqlite"))
    parser.add_argument("--last",type=int,default=5,help="Show last N completed paper trades")
    parser.add_argument("--json",action="store_true",help="Output structured read-only JSON")
    args=parser.parse_args()
    if not 1 <= args.last <= 1000:
        parser.error("Last-trade count must be 1-1000")
    result=review_forward_trades(args.ledger)
    result["trades"]=result["trades"][-args.last:]
    if args.json:
        print(json.dumps(result,indent=2))
        return 0
    print("ELMS BTC — HYPOTHETICAL CLOSED TRADE REVIEW (NOT COINBASE FILLS)")
    print(f"Completed paper trades in full ledger: {result['completed_trades']}")
    print(f"Modeled total closed net P&L USD: {result.get('total_simulated_closed_net_pnl_usd','UNKNOWN')}")
    for n,trade in enumerate(result["trades"],start=1):
        print(f"\nTrade #{n} | {trade['side']} {trade['contracts']} contracts "
              f"({trade['btc_equivalent']} BTC equivalent) | {trade['exit_reason']}")
        print(f"  Entry candle START UTC: {trade['entry_candle_start_utc']}")
        print(f"  Exit candle START UTC:  {trade['exit_candle_start_utc']}")
        print(f"  Simulated entry / exit: ${trade['entry_simulated_fill_usd_per_btc']} / "
              f"${trade['exit_simulated_fill_usd_per_btc']} per BTC")
        print(f"  Proposed stop / target: ${trade['hypothetical_stop_usd_per_btc']} / "
              f"${trade['hypothetical_target_usd_per_btc']}")
        print(f"  Notional USD: {trade['initial_paper_notional_usd']}; "
              f"notional/account ratio: {trade['effective_account_notional_ratio_x']}x")
        print(f"  Gross P&L: {trade['gross_pnl_usd']}; entry fee: {trade['entry_fee_usd']}; "
              f"exit fee: {trade['exit_fee_usd']}; net: {trade['closed_net_pnl_usd']}")
        print(f"  Candle-start elapsed minutes: {trade['holding_candle_start_difference_minutes']}")
    print("\nNOTE: Intrabar execution time is UNKNOWN. No real trades, actual leverage, "
          "funding settlement, verified margin or guaranteed protective fills.")
    return 0


if __name__=="__main__":
    raise SystemExit(main())
