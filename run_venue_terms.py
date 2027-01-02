"""Analyze a saved Coinbase CDE BTC futures product record, offline only."""
import argparse
import json
from pathlib import Path
from venue_terms import contract_terms

def main():
    p=argparse.ArgumentParser(description="Read-only offline Coinbase futures terms study")
    p.add_argument("--snapshot",type=Path,default=Path("docs/coinbase_btc_contract_2026-12-31.json"))
    p.add_argument("--price",default="50000")
    p.add_argument("--contracts",type=int,default=1)
    a=p.parse_args()
    result=contract_terms(json.loads(a.snapshot.read_text(encoding="utf-8")),
                          reference_price=a.price,contracts=a.contracts)
    print(json.dumps(result,indent=2))
    return 0
if __name__=="__main__":
    raise SystemExit(main())
