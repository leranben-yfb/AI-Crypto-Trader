"""Print saved read-only hypothetical BTC paper account and shadow health."""
from __future__ import annotations
import argparse
import json
from pathlib import Path
from paper_health import local_health

def main():
    p=argparse.ArgumentParser(description="Inspect local BTC paper state without Coinbase access")
    p.add_argument("--ledger",type=Path,default=Path("runtime/paper_account.sqlite"))
    p.add_argument("--journal",type=Path,default=Path("runtime/shadow_decisions.json"))
    p.add_argument("--max-lag-bars",type=int,default=2)
    p.add_argument("--heartbeat",type=Path,default=Path("runtime/paper_monitor_heartbeat.json"))
    a=p.parse_args()
    print(json.dumps(local_health(a.ledger,a.journal,max_lag_bars=a.max_lag_bars,heartbeat_path=a.heartbeat),indent=2))
    return 0

if __name__=="__main__":
    raise SystemExit(main())
