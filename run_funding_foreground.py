"""Supervised foreground read-only FINAL CDE BTC funding sampler.

This is not a scheduled service, trading agent, or funding history backfill.
It reads the latest *final* venue funding record; the underlying journal
deduplicates source hours and reports missed hours as UNKNOWN. Errors halt
the process rather than hiding an interruption.
"""
from __future__ import annotations
from read_only_btc_client import read_only_btc

import argparse
import json
import sys
import time
from pathlib import Path

from run_final_funding_once import collect_latest
from shadow_journal import exclusive_lock


def run_funding_foreground(client, *, journal: Path = Path("runtime/btc_final_funding.json"),
                           interval_seconds: int = 300,
                           max_cycles: int | None = None,
                           sleep=time.sleep, emit=print) -> list[dict]:
    if type(interval_seconds) is not int or not 60 <= interval_seconds <= 3600:
        raise ValueError("Funding polling must be every 60-3600 seconds")
    if max_cycles is not None and (type(max_cycles) is not int or max_cycles < 1):
        raise ValueError("max_cycles must be a positive integer")
    client = read_only_btc(client)
    journal = Path(journal)
    output = []
    # A separate long-lived runner lock does not collide with the journal's
    # short-lived atomic-write lock. It stops two foreground collectors from
    # independently claiming control over the same local journal.
    with exclusive_lock(journal.with_name(journal.name + ".runner")):
        scan = 0
        while max_cycles is None or scan < max_cycles:
            # Any SDK/journal error HALTS; never print raw exception details.
            data = collect_latest(client, journal)
            scan += 1
            record = data["event"]
            summary = data["history"]
            line = {
                "scan": scan,
                "status": record["status"],
                "final_hour_utc": record["observation"]["funding_time_utc"],
                "final_rate_fraction": record["observation"]["final_rate_fraction"],
                "unique_final_hours": summary["observed_final_hours"],
                "unobserved_intervals_between_records": summary["unobserved_hourly_intervals_between_records"],
                "newly_identified_missing_hours": record["missing_hourly_intervals_since_previous"],
                "mode": "READ_ONLY_FUNDING_FOREGROUND"
            }
            emit(json.dumps(line, sort_keys=True), flush=True)
            output.append(line)
            if max_cycles is None or scan < max_cycles:
                sleep(interval_seconds)
    return output


def main() -> int:
    p = argparse.ArgumentParser(description="Supervised Coinbase BTC finalized funding monitor")
    p.add_argument("--key-file", type=Path, required=True)
    p.add_argument("--journal", type=Path, default=Path("runtime/btc_final_funding.json"))
    p.add_argument("--interval-seconds", type=int, default=300)
    p.add_argument("--max-cycles", type=int, default=None,
                   help="Bounded validation, exit automatically after this many successful scans")
    args = p.parse_args()
    if not args.key_file.is_file():
        p.error("External read-only key file not found")
    try:
        from coinbase.rest import RESTClient
        client = RESTClient(key_file=str(args.key_file), timeout=20)
        print("Read-only final funding monitor started; Ctrl+C stops.", flush=True)
        run_funding_foreground(client, journal=args.journal,
                               interval_seconds=args.interval_seconds,
                               max_cycles=args.max_cycles)
        print("Final funding monitor stopped normally. No orders sent.", flush=True)
        return 0
    except KeyboardInterrupt:
        print("Funding monitor stopped by user. No orders sent.", flush=True)
        return 0
    except Exception as error:
        print(f"Final funding monitor HALTED ({type(error).__name__}); no orders sent.",
              file=sys.stderr, flush=True)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
