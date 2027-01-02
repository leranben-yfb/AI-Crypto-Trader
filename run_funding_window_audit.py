"""Analyze observed finalized funding for a past hourly interval (offline)."""
import argparse
import json
from pathlib import Path
from final_funding_journal import read_history
from funding_window_audit import funding_window_audit

def main():
    p=argparse.ArgumentParser(description="Offline historical final funding coverage")
    p.add_argument("--journal",type=Path,default=Path("runtime/btc_final_funding.json"))
    p.add_argument("--start",required=True,help="UTC hour boundary, EXCLUSIVE")
    p.add_argument("--end",required=True,help="UTC hour boundary, INCLUSIVE")
    p.add_argument("--side",choices=["LONG","SHORT"],default="LONG")
    p.add_argument("--contracts",type=int,default=1)
    p.add_argument("--reference-price",default="50000")
    a=p.parse_args()
    output=funding_window_audit(read_history(a.journal),start_utc=a.start,
       end_utc=a.end,side=a.side,contracts=a.contracts,
       reference_btc_usd=a.reference_price)
    print(json.dumps(output,indent=2))
    return 0

if __name__=="__main__":
    raise SystemExit(main())
