"""Offline BTC CDE stress comparison using a SAVED read-only contract record."""
from __future__ import annotations
import argparse
import json
from pathlib import Path
from contract_aware_stress import compare_margin_shocks

def main():
    p=argparse.ArgumentParser(description="BTC reported-margin-rate adverse shock research")
    p.add_argument("--snapshot",type=Path,default=Path("docs/coinbase_btc_contract_2026-12-31.json"))
    p.add_argument("--side",choices=["LONG","SHORT"],default="LONG")
    p.add_argument("--price",default="50000")
    p.add_argument("--contracts",type=int,default=1)
    p.add_argument("--equity",default="10000")
    p.add_argument("--shocks",nargs="+",default=["0","5","10"])
    p.add_argument("--funding-hours",type=int,default=1)
    p.add_argument("--fee-rate",default="0.001")
    p.add_argument("--slippage-bps",default="5")
    a=p.parse_args()
    snapshot=json.loads(a.snapshot.read_text(encoding="utf-8"))
    output=compare_margin_shocks(snapshot,side=a.side,reference_price=a.price,
                                 contracts=a.contracts,paper_equity=a.equity,
                                 shock_pcts=tuple(a.shocks),funding_hours=a.funding_hours,
                                 fee_rate=a.fee_rate,slippage_bps=a.slippage_bps)
    print(json.dumps(output,indent=2))
    return 0

if __name__=="__main__":
    raise SystemExit(main())
