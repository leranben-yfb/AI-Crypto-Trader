"""Read-only foreground shadow monitor. Does not trade or execute paper fills.

Uses an authenticated *read-only* Coinbase key, but only calls market_snapshot()
and records one research decision per completed 15m bar. Run in a terminal and
stop with Ctrl+C. This is not a Windows service or an unattended trading daemon.
"""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

from crypto_market import market_snapshot
from shadow_journal import record_snapshot


def poll_once(client, journal: Path) -> dict:
    return record_snapshot(journal, market_snapshot(client))


def run_foreground(client, journal: Path, *, interval_seconds: int = 60,
                   max_cycles: int | None = None) -> None:
    if not 30 <= interval_seconds <= 900:
        raise ValueError("Polling interval must be 30–900 seconds")
    if max_cycles is not None and max_cycles < 1:
        raise ValueError("Invalid max_cycles")
    index = 0
    while max_cycles is None or index < max_cycles:
        index += 1
        try:
            result = poll_once(client, journal)
            item = result["entry"]
            print(f"{item['bar_close_utc']} {result['status']} {item['action']}", flush=True)
        except FileExistsError:
            # Another process is active; do not compete for state. Exiting is safer.
            raise RuntimeError("Journal already locked by another process")
        except Exception as exc:
            print(f"Shadow read failed: {type(exc).__name__}; no candidate recorded.", file=sys.stderr, flush=True)
        if max_cycles is None or index < max_cycles:
            time.sleep(interval_seconds)


def main():
    parser = argparse.ArgumentParser(description="Read-only BTC shadow research monitor")
    parser.add_argument("--key-file", required=True, type=Path)
    parser.add_argument("--journal", type=Path, default=Path("runtime/shadow_decisions.json"))
    parser.add_argument("--interval-seconds", type=int, default=60)
    parser.add_argument("--max-cycles", type=int, default=None,
                        help="Optional bounded test: exit after this many scans")
    args = parser.parse_args()
    if not args.key_file.is_file():
        parser.error("API key file does not exist")
    try:
        from coinbase.rest import RESTClient
        client = RESTClient(key_file=str(args.key_file), timeout=15)
        print("ELMS read-only shadow monitor started; press Ctrl+C to stop.", flush=True)
        run_foreground(client, args.journal, interval_seconds=args.interval_seconds,
                       max_cycles=args.max_cycles)
        if args.max_cycles is not None:
            print(f"Shadow monitor completed {args.max_cycles} scan cycle(s). No orders submitted.", flush=True)
    except KeyboardInterrupt:
        print("Shadow monitor stopped. No orders were submitted.", flush=True)
        return 0
    except Exception as exc:
        print(f"Shadow monitor stopped ({type(exc).__name__}). No orders submitted.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
