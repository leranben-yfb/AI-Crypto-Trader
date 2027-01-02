"""Inspect saved genuine paper fills and their hypothetical cash, offline."""
import argparse
import json
from pathlib import Path

from forward_paper_audit import audit_forward_paper


def main():
    p = argparse.ArgumentParser(description="ELMS offline forward paper-fill reconciliation")
    p.add_argument("--ledger", type=Path, default=Path("runtime/paper_account.sqlite"))
    args = p.parse_args()
    print(json.dumps(audit_forward_paper(args.ledger), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
