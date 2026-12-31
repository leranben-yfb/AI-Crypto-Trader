"""One-click friendly read-only status inspection of BTC research progress."""
import argparse
import json
import sys
from pathlib import Path

from operator_status import operator_status, format_operator_status


def main():
    parser=argparse.ArgumentParser(description="ELMS BTC local read-only monitoring status")
    parser.add_argument("--ledger",type=Path,default=Path("runtime/paper_account.sqlite"))
    parser.add_argument("--journal",type=Path,default=Path("runtime/shadow_decisions.json"))
    parser.add_argument("--funding-journal",type=Path,default=Path("runtime/btc_final_funding.json"))
    parser.add_argument("--heartbeat",type=Path,default=Path("runtime/paper_monitor_heartbeat.json"))
    parser.add_argument("--json",action="store_true")
    args=parser.parse_args()
    try:
        data=operator_status(ledger=args.ledger,journal=args.journal,
                             funding_journal=args.funding_journal,heartbeat=args.heartbeat)
        print(json.dumps(data,indent=2) if args.json else format_operator_status(data))
        return 0
    except (ValueError, OSError, KeyError, TypeError) as exc:
        # Never print raw database contents, account IDs or private paths.
        print(f"ELMS read-only status unavailable ({type(exc).__name__}). "
              "If monitoring is updating files, retry status later. "
              "No Coinbase orders or paper-account changes.",
              file=sys.stderr)
        return 1


if __name__=="__main__":
    raise SystemExit(main())
