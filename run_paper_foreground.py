"""Supervised read-only Coinbase BTC research-to-paper polling loop.

Runs the existing one-shot sync at a bounded interval. All brokerage calls are
read-only; there is no create_order/import from a trading adapter. A failed
cycle stops the process instead of repeatedly attempting to resume corrupted
or incomplete paper state. No Windows Service or scheduler is installed.
"""
from __future__ import annotations
from read_only_btc_client import read_only_btc

import argparse
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from paper_sync import synchronize_once
from paper_heartbeat import write_heartbeat
from shadow_journal import exclusive_lock


def run_paper_foreground(client, *, interval_seconds: int = 60,
                         max_cycles: int | None = None, sync_kwargs: dict | None = None,
                         sleep=time.sleep, emit=print,
                         heartbeat_path: Path | None = None) -> list[dict]:
    if not isinstance(interval_seconds, int) or not 30 <= interval_seconds <= 900:
        raise ValueError("Interval must be 30 to 900 seconds")
    if max_cycles is not None and (not isinstance(max_cycles, int) or max_cycles < 1):
        raise ValueError("max_cycles must be a positive integer")
    client = read_only_btc(client)
    kwargs = sync_kwargs or {}
    results = []
    count = 0
    # The heartbeat lock lives across sleeping AND scanning, so two monitor
    # processes cannot both claim to be the foreground owner.
    from contextlib import nullcontext
    guard = exclusive_lock(heartbeat_path) if heartbeat_path is not None else nullcontext()
    with guard:
        try:
            while max_cycles is None or count < max_cycles:
                # Sync failures halt rather than silently retrying.
                response = synchronize_once(client, **kwargs)
                count += 1
                result = {
                    "scan": count,
                    "observed_at_utc": datetime.now(timezone.utc).isoformat(),
                    "signal": response["research_scan"]["action"],
                    "signal_status": response["research_scan"]["status"],
                    "new_completed_candles": response["historical_candles_processed_this_run"],
                    "hypothetical_equity_usd": response["ledger"]["simulator"]["equity_usd"],
                    "paper_position_open": response["ledger"]["simulator"]["has_position"],
                    "paper_closed_trades": response["ledger"]["simulator"]["closed_trades"],
                    "new_simulated_fills": len(response["new_fill_events"]),
                }
                if heartbeat_path is not None:
                    write_heartbeat(heartbeat_path, state="RUNNING", cycles=count)
                emit(json.dumps(result, sort_keys=True), flush=True)
                results.append(result)
                if max_cycles is None or count < max_cycles:
                    sleep(interval_seconds)
        except KeyboardInterrupt:
            if heartbeat_path is not None:
                write_heartbeat(heartbeat_path, state="STOPPED", cycles=count)
            raise
        except Exception:
            if heartbeat_path is not None:
                write_heartbeat(heartbeat_path, state="HALTED", cycles=count)
            raise
        else:
            if heartbeat_path is not None:
                write_heartbeat(heartbeat_path, state="STOPPED", cycles=count)
    return results


def main() -> int:
    p = argparse.ArgumentParser(description="Supervised BTC read-only/paper monitor")
    p.add_argument("--key-file", required=True, type=Path,
                   help="Existing external READ-ONLY Coinbase credential JSON")
    p.add_argument("--interval-seconds", type=int, default=60)
    p.add_argument("--max-cycles", type=int, default=None,
                   help="For validation, end automatically after N successful cycles")
    p.add_argument("--days", type=int, default=2)
    p.add_argument("--equity", default="10000")
    p.add_argument("--heartbeat", type=Path, default=Path("runtime/paper_monitor_heartbeat.json"))
    args = p.parse_args()
    if not args.key_file.is_file():
        p.error("Read-only credential JSON not found")
    try:
        from coinbase.rest import RESTClient
        client = RESTClient(key_file=str(args.key_file), timeout=20)
        print("ELMS BTC read-only paper monitor running; Ctrl+C to stop.", flush=True)
        run_paper_foreground(client, interval_seconds=args.interval_seconds,
                             max_cycles=args.max_cycles,
                             sync_kwargs={"paper_equity": args.equity, "lookback_days": args.days},
                             heartbeat_path=args.heartbeat)
        print("ELMS paper monitoring finished. No Coinbase orders submitted.", flush=True)
        return 0
    except KeyboardInterrupt:
        print("ELMS paper monitor stopped. No Coinbase orders submitted.", flush=True)
        return 0
    except Exception as exc:
        print(f"ELMS paper monitor HALTED ({type(exc).__name__}). Check paper state; no orders submitted.",
              file=sys.stderr, flush=True)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
