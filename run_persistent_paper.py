"""Replay observed BTC research signals into a durable *offline* paper ledger.

All inputs are local files. Coinbase API keys, client, and exchange order
methods are NEVER imported or used by this script.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from durable_paper_bridge import update_paper_ledger
from historical_data import load_history
from persistent_paper import PaperLedger
from shadow_journal import load_journal


def main():
    parser = argparse.ArgumentParser(description="Offline restart-safe BTC paper ledger replay")
    parser.add_argument("--history-file", type=Path,
                        default=Path("runtime/shadow_recent_history.json"))
    parser.add_argument("--journal", type=Path,
                        default=Path("runtime/shadow_decisions.json"))
    parser.add_argument("--ledger", type=Path,
                        default=Path("runtime/paper_account.sqlite"))
    parser.add_argument("--equity", default="10000",
                        help="Fixed hypothetical initial paper equity USD, never a deposit")
    parser.add_argument("--output", type=Path,
                        default=Path("runtime/persistent_paper_report.json"))
    args = parser.parse_args()
    try:
        history = load_history(args.history_file)
        shadow = load_journal(args.journal)
        with PaperLedger(args.ledger, starting_equity=args.equity) as paper:
            outcome = update_paper_ledger(history, shadow, paper)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(outcome, indent=2), encoding="utf-8")
        print(json.dumps(outcome, indent=2))
        print("Report:", args.output)
        return 0
    except Exception as exc:
        print(f"Offline durable paper replay blocked: {type(exc).__name__}. No exchange orders.",
              file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
