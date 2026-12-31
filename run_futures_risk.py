"""Offline, assumption-driven BTC futures stress research. NO EXCHANGE CALLS."""
import argparse
import json
from futures_risk_research import stress_position

def main():
    p=argparse.ArgumentParser(description="Hypothetical BTC futures funding/margin shock")
    p.add_argument("--side",choices=["LONG","SHORT"],default="LONG")
    p.add_argument("--contracts",type=int,default=1)
    p.add_argument("--entry",default="50000",help="Hypothetical BTC reference USD")
    p.add_argument("--equity",default="10000",help="Hypothetical cash/equity USD")
    p.add_argument("--adverse-move-pct",default="5")
    p.add_argument("--hours-held",type=int,default=24)
    p.add_argument("--hourly-funding-rate",default="0.0001",
                   help="Assumed signed funding as fraction per hour; NOT venue-verified")
    p.add_argument("--maintenance-fraction",default="0.10",
                   help="Illustrative maintenance fraction, NOT actual Coinbase margin")
    p.add_argument("--fee-rate",default="0.001")
    p.add_argument("--slippage-bps",default="5")
    a=p.parse_args()
    result=stress_position(
        side=a.side,contracts=a.contracts,entry_price=a.entry,
        initial_paper_equity=a.equity,adverse_move_pct=a.adverse_move_pct,
        hours_held=a.hours_held,hourly_funding_rate=a.hourly_funding_rate,
        maintenance_fraction=a.maintenance_fraction,
        fee_rate_per_side=a.fee_rate,slippage_bps_per_side=a.slippage_bps)
    print(json.dumps(result,indent=2))
    return 0

if __name__=="__main__":
    raise SystemExit(main())
