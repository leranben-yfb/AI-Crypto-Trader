"""Read Coinbase U.S. futures account margin summary for LOCAL diagnostics only.

Uses the existing read-only CDP key. Does not place orders, persist private
account data, or print exact account amounts by default. Returns a
research-only classification that is NEVER trade authorization.
"""
from __future__ import annotations
import argparse
import json
import sys
from pathlib import Path

from coinbase_probe import normalize
from futures_account_guard import assess_futures_account


def inspect_account(client, *, minimum_reference_collateral: str = "50") -> dict:
    raw = normalize(client.get_futures_balance_summary())
    account = raw.get("balance_summary", raw.get("futures_balance_summary", raw))
    return assess_futures_account(account, minimum_reference_collateral=minimum_reference_collateral)


def main():
    p = argparse.ArgumentParser(description="Read-only Coinbase account margin diagnostic")
    p.add_argument("--key-file", required=True, type=Path)
    p.add_argument("--illustrative-minimum", default="50",
                   help="Research-only USD threshold; NOT venue margin approval")
    p.add_argument("--show-amounts", action="store_true",
                   help="Print account-level financial metrics locally (do not share)")
    args = p.parse_args()
    if not args.key_file.is_file():
        p.error("Local read-only key JSON not found")
    try:
        from coinbase.rest import RESTClient
        client = RESTClient(key_file=str(args.key_file), timeout=20)
        result = inspect_account(client,
                                 minimum_reference_collateral=args.illustrative_minimum)
        if not args.show_amounts:
            result["metrics"] = {k: "REDACTED" if v is not None else None
                                 for k, v in result.get("metrics", {}).items()}
        print(json.dumps(result, indent=2))
        return 0
    except Exception as exc:
        print(f"Read-only account diagnostic unavailable ({type(exc).__name__}); no orders placed.",
              file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
