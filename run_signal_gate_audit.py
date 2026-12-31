"""Inspect genuine observed BTC FLAT/WATCH diagnostics, offline."""
import argparse
import json
from pathlib import Path
from signal_gate_audit import summarize_signal_gates

def main():
    p=argparse.ArgumentParser(description="Offline BTC observed signal blocker audit")
    p.add_argument("--journal",type=Path,default=Path("runtime/shadow_decisions.json"))
    a=p.parse_args()
    print(json.dumps(summarize_signal_gates(a.journal),indent=2))
    return 0

if __name__=="__main__":
    raise SystemExit(main())
