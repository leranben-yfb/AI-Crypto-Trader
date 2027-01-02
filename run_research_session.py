"""One supervised READ-ONLY BTC research session: paper + finalized funding.

Combines EXISTING collectors with one SDK client, preserves both journals and
SQLite. This is not a transactional two-dataset commit: if the later funding
step fails, a successful earlier paper sync remains durable. Such failure
HALTS immediately; next run is idempotent and never backfills unknown funding.

No real orders, scheduling, user account reads or execution privileges.
"""
from __future__ import annotations
from read_only_btc_client import read_only_btc
import argparse
import json
import sys
import time
from contextlib import ExitStack
from datetime import datetime, timezone
from pathlib import Path

from paper_heartbeat import write_heartbeat
from paper_sync import synchronize_once
from historical_data import load_history
from market_archive import ingest_market_checkpoint
from run_final_funding_once import collect_latest
from shadow_journal import exclusive_lock
from venue_calendar import is_confirmed_closed_at
from monitor_failure_report import record_monitor_failure, failure_code
from adaptive_forward_paper import advance_adaptive_forward
from shadow_journal import load_journal

HEARTBEAT = Path("runtime/paper_monitor_heartbeat.json")
FUNDING = Path("runtime/btc_final_funding.json")


def run_research_session(client, *, interval_seconds: int = 300,
                         max_cycles: int | None = None, days: int = 2,
                         equity: str = "10000",
                         heartbeat_path: Path = HEARTBEAT,
                         funding_path: Path = FUNDING,
                         archive_path: Path | None = None,
                         adaptive_shadow: bool = False,
                         adaptive_path: Path = Path('runtime/adaptive_paper_v1.sqlite'),
                         fixed_control_path: Path = Path('runtime/paired_fixed_control_v1.sqlite'),
                         shadow_journal_path: Path = Path('runtime/shadow_decisions.json'),
                         sleep=time.sleep, emit=print,
                         clock=lambda: datetime.now(timezone.utc)) -> list[dict]:
    """Hold both existing monitor ownership locks throughout EVERY cycle."""
    if type(interval_seconds) is not int or not 60 <= interval_seconds <= 900:
        raise ValueError("Interval must be 60-900 seconds")
    if max_cycles is not None and (type(max_cycles) is not int or max_cycles < 1):
        raise ValueError("max_cycles must be positive")
    if type(days) is not int or not 1 <= days <= 7:
        raise ValueError("History window must be 1-7 days")
    if type(adaptive_shadow) is not bool:
        raise ValueError("Adaptive research toggle must be boolean")
    client = read_only_btc(client)
    heartbeat_path = Path(heartbeat_path)
    funding_path = Path(funding_path)
    funding_runner = funding_path.with_name(funding_path.name + ".runner")
    count = 0
    stage = "startup"
    results = []
    with ExitStack() as stack:
        # Same locks as individual foreground collectors; conflict fails
        # before any network request or simulated ledger modification.
        stack.enter_context(exclusive_lock(heartbeat_path))
        stack.enter_context(exclusive_lock(funding_runner))
        try:
            while max_cycles is None or count < max_cycles:
                if is_confirmed_closed_at(clock()):
                    # Explicit Dec 31 2026 official venue maintenance window.
                    # Do not call Coinbase, claim a closed candle or generate
                    # synthetic FLAT. Keep heartbeat until market reopens.
                    count += 1
                    line = {
                        "mode": "READ_ONLY_COMBINED_RESEARCH_SESSION",
                        "scan": count,
                        "observed_at_utc": clock().isoformat(),
                        "market_status": "CONFIRMED_SCHEDULED_CDE_MAINTENANCE",
                        "paper_signal": None,
                        "paper_signal_status": "NOT_EVALUATED_MARKET_CLOSED",
                        "new_completed_candles": 0,
                        "new_paper_fills": 0,
                        "trade_authorized": False
                    }
                    write_heartbeat(heartbeat_path, state="RUNNING", cycles=count)
                    emit(json.dumps(line,sort_keys=True),flush=True)
                    results.append(line)
                    if max_cycles is None or count < max_cycles:
                        sleep(interval_seconds)
                    continue
                # Both use read-only endpoints. They persist independently:
                # a failure in funding after paper DOES NOT undo the paper
                # SQLite state or shadow observation.
                stage = "paper_market_sync"
                paper = synchronize_once(client, paper_equity=equity, lookback_days=days)
                stage = "final_funding_observation"
                funding = collect_latest(client, funding_path)
                archive = None
                if archive_path is not None:
                    stage = "market_archive_checkpoint"
                    # Historical market archive is separate from paper/funding
                    # transactions. Failure halts without rolling either back.
                    archive = ingest_market_checkpoint(
                        load_history(Path(paper["market_history_checkpoint"])),
                        archive_path=archive_path)
                adaptive = None
                fixed_control = None
                if adaptive_shadow:
                    stage = "adaptive_paper_sync"
                    # The original snapshot was already fetched and saved by
                    # synchronize_once. This independent paper model reads
                    # exactly the same real saved data and genuine signal
                    # journal; it never connects to any trading endpoint.
                    saved = load_history(Path(paper["market_history_checkpoint"]))
                    observed_signals=load_journal(shadow_journal_path)
                    observation_time=int(clock().timestamp())
                    fixed_control = advance_adaptive_forward(
                        saved, observed_signals,
                        ledger_path=fixed_control_path, starting_equity=equity,
                        now_unix=observation_time,policy_mode="fixed")
                    adaptive = advance_adaptive_forward(
                        saved, observed_signals,
                        ledger_path=adaptive_path, starting_equity=equity,
                        now_unix=observation_time,policy_mode="adaptive")
                stage = "status_heartbeat"
                count += 1
                line = {
                    "mode": "READ_ONLY_COMBINED_RESEARCH_SESSION",
                    "scan": count,
                    "observed_at_utc": datetime.now(timezone.utc).isoformat(),
                    "paper_signal": paper["research_scan"]["action"],
                    "paper_signal_status": paper["research_scan"]["status"],
                    "paper_signal_reasons": paper["research_scan"].get("reasons", []),
                    "observed_timeframe_trends": paper["research_scan"].get("observed_trends"),
                    "new_completed_candles": paper["historical_candles_processed_this_run"],
                    "confirmed_nontradable_15m_candles_skipped": paper.get("confirmed_nontradable_15m_candles_skipped",0),
                    "paper_hypothetical_equity_usd": paper["ledger"]["simulator"]["equity_usd"],
                    "paper_has_position": paper["ledger"]["simulator"]["has_position"],
                    "new_paper_fills": len(paper["new_fill_events"]),
                    "funding_final_hour_utc": funding["event"]["observation"]["funding_time_utc"],
                    "funding_status": funding["event"]["status"],
                    "unique_observed_final_hours": funding["history"]["observed_final_hours"],
                    "unknown_funding_hours_between_records": funding["history"]["unobserved_hourly_intervals_between_records"],
                }
                if archive is not None:
                    line["new_archived_15m_candles"] = archive["new_candles"]["15m"]
                    line["archive_total_15m_candles"] = archive["timeframe_coverage"]["15m"]["saved_candles"]
                    line["archive_missing_15m_candles"] = archive["historical_missing_15m_candles_between_saved_records"]
                if adaptive is not None:
                    line["adaptive_paper_status"] = adaptive["status"]
                    line["adaptive_paper_open_position"] = adaptive["open_position"]
                    line["adaptive_paper_closed_trades"] = adaptive["closed_trades"]
                    line["adaptive_paper_equity_usd"] = adaptive["paper_equity_usd"]
                    line["adaptive_paper_stop_effective"] = adaptive["current_stop"]
                    line["adaptive_paper_new_stop_proposals"] = adaptive["adjustments"]
                    line["adaptive_paper_new_fills"] = adaptive["new_simulated_fills"]
                    line["adaptive_paper_processed_real_candles"] = adaptive["processed_real_15m_bars"]
                    line["adaptive_trade_authorized"] = False
                    line["paired_fixed_control_equity_usd"] = fixed_control["paper_equity_usd"]
                    line["paired_fixed_control_closed_trades"] = fixed_control["closed_trades"]
                    line["paired_fixed_control_open_position"] = fixed_control["open_position"]
                write_heartbeat(heartbeat_path, state="RUNNING", cycles=count)
                emit(json.dumps(line, sort_keys=True), flush=True)
                results.append(line)
                if max_cycles is None or count < max_cycles:
                    sleep(interval_seconds)
        except KeyboardInterrupt:
            write_heartbeat(heartbeat_path, state="STOPPED", cycles=count)
            raise
        except Exception as error:
            try:
                record_monitor_failure(heartbeat_path, stage=stage,
                                       error=error, cycle=count)
            except OSError:
                pass
            write_heartbeat(heartbeat_path, state="HALTED", cycles=count)
            raise
        else:
            write_heartbeat(heartbeat_path, state="STOPPED", cycles=count)
    return results


def main() -> int:
    p = argparse.ArgumentParser(description="Supervised READ-ONLY BTC paper plus funding")
    p.add_argument("--key-file", type=Path, required=True)
    p.add_argument("--interval-seconds", type=int, default=300)
    p.add_argument("--max-cycles", type=int, default=None)
    p.add_argument("--days", type=int, default=2)
    p.add_argument("--equity", default="10000")
    p.add_argument("--archive", type=Path, default=Path("runtime/btc_market_archive.sqlite"))
    p.add_argument("--adaptive-shadow", action="store_true",
                   help="Start or resume independent forward-only adaptive research (NO orders)")
    p.add_argument("--adaptive-path",type=Path,default=Path("runtime/adaptive_paper_v1.sqlite"))
    p.add_argument("--fixed-control-path",type=Path,
                   default=Path("runtime/paired_fixed_control_v1.sqlite"))
    args = p.parse_args()
    if not args.key_file.is_file():
        p.error("Read-only credential JSON not found")
    try:
        from coinbase.rest import RESTClient
        client = RESTClient(key_file=str(args.key_file), timeout=20)
        print("ELMS read-only combined research session started; Ctrl+C to stop.", flush=True)
        run_research_session(client, interval_seconds=args.interval_seconds,
                             max_cycles=args.max_cycles, days=args.days,
                             equity=args.equity, archive_path=args.archive,
                             adaptive_shadow=args.adaptive_shadow,
                             adaptive_path=args.adaptive_path,
                             fixed_control_path=args.fixed_control_path)
        print("ELMS research session stopped normally. No Coinbase orders sent.", flush=True)
        return 0
    except KeyboardInterrupt:
        print("ELMS research session stopped by user. No orders sent.", flush=True)
        return 0
    except Exception as error:
        print(f"ELMS research session HALTED ({type(error).__name__}; code={failure_code(error)}). "
              "See runtime/research_last_failure.json for the failing stage. No orders sent.",
              file=sys.stderr, flush=True)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
