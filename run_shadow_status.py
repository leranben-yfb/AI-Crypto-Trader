"""Print local BTC shadow observation status, no network or credentials."""
from __future__ import annotations
import argparse
import json
from pathlib import Path
from shadow_status import summarize

def main():
    p=argparse.ArgumentParser(description="ELMS read-only BTC shadow monitor status")
    p.add_argument("--journal",type=Path,default=Path("runtime/shadow_decisions.json"))
    args=p.parse_args()
    print(json.dumps(summarize(args.journal),indent=2))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
