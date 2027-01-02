"""Secure public-only Coinbase US futures market-depth WebSocket transport.

Runs in its OWN supervised foreground window, alongside but WITHOUT touching
the existing 5-minute monitor, SQLite accounts, or trading credentials.
Only subscribe messages for level2, market_trades and heartbeats are emitted.
Exact product BIP-20DEC30-CDE MUST return a verified snapshot. A live public
connection alone does NOT mean the contract provides a futures book.

Runtime writes a small local gitignored status summary (no raw trade IDs,
user account records, private keys, or order requests). Never submit orders.
"""
from __future__ import annotations

import argparse
import json
import os
import time
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from crypto_market import PRODUCT_ID
from live_futures_flow_research import FuturesFlowResearch, summarize_position_flow_risk
from adaptive_status import inspect_adaptive
from original_paper_side import inspect_original_paper_side
from live_flow_sample_archive import append_market_research_sample
from stream_failure_diagnostics import error_classification

PUBLIC_HOST="wss://advanced-trade-ws.coinbase.com"
CHANNELS=("level2","market_trades","heartbeats")
DEFAULT_STATUS=Path("runtime/futures_flow_status.json")
DEFAULT_PAPER=Path("runtime/adaptive_paper_v1.sqlite")
DEFAULT_BASELINE=Path("runtime/paper_account.sqlite")
DEFAULT_SAMPLES=Path("runtime/futures_flow_samples.sqlite")


def subscribe_messages(product_id: str=PRODUCT_ID) -> tuple[dict,...]:
    if product_id!=PRODUCT_ID:
        raise ValueError("Only exact research BTC US futures product may be subscribed")
    # Coinbase's heartbeats channel is connection-wide. Its documented
    # example omits product_ids and the official SDK subscribes with [].
    # Only market-bearing channels request the EXACT BTC futures contract.
    return tuple(({"type":"subscribe","channel":"heartbeats"}
                  if channel=="heartbeats" else
                  {"type":"subscribe","product_ids":[product_id],"channel":channel})
                 for channel in CHANNELS)


def save_status(path: Path, record: dict) -> None:
    """Atomic sanitized research diagnostics; no raw WebSocket messages."""
    if record.get("mode")!="LIVE_FUTURES_ORDER_FLOW_RESEARCH_ONLY" or record.get("trade_authorized") is not False:
        raise ValueError("Unsafe market-depth status document")
    path=Path(path)
    path.parent.mkdir(parents=True,exist_ok=True)
    temp=path.with_name(path.name+".tmp")
    try:
        with temp.open("w",encoding="utf-8") as out:
            json.dump(record,out,sort_keys=True)
            out.flush()
            os.fsync(out.fileno())
        os.replace(temp,path)
    finally:
        temp.unlink(missing_ok=True)


def _status(state: FuturesFlowResearch, *, clock, stream_state: str,
            connection: int, observations: int, last_error_code=None,
            paper_ledger: Path=DEFAULT_PAPER,
            baseline_ledger: Path=DEFAULT_BASELINE) -> dict:
    report=state.inspect(now=clock())
    try:
        position=inspect_adaptive(paper_ledger)
        position_risk=summarize_position_flow_risk(report,position)
    except (ValueError,KeyError,TypeError,sqlite3.Error,OSError):
        # The 15m paper updater can be committing simultaneously. Never
        # let a local inspection failure authorize or halt live data research.
        position_risk={"mode":"PAPER_POSITION_LIVE_FLOW_ALERTS_ONLY",
                       "status":"LOCAL_PAPER_POSITION_READ_UNAVAILABLE",
                       "trade_authorized":False,"stop_adjustment_authorized":False,
                       "risk_flags":["PAPER_STATE_UNVERIFIED"]}
    try:
        original=inspect_original_paper_side(baseline_ledger)
        original_risk=summarize_position_flow_risk(report,original)
    except (ValueError,KeyError,TypeError,sqlite3.Error,OSError):
        original_risk={"mode":"PAPER_POSITION_LIVE_FLOW_ALERTS_ONLY",
                       "status":"ORIGINAL_PAPER_READ_UNAVAILABLE",
                       "trade_authorized":False,"stop_adjustment_authorized":False,
                       "risk_flags":["PAPER_STATE_UNVERIFIED"]}
    return {**report,
            "original_fixed_paper_flow_risk":original_risk,
            "open_paper_position_flow_risk":position_risk,
            "stream_state":stream_state,
            "session_connection_attempts":connection,
            "processed_public_ws_envelopes":observations,
            "last_error_code":last_error_code,
            "updated_at_utc":clock().isoformat(),
            "trade_authorized":False}


def supervise_stream(*, status_path: Path=DEFAULT_STATUS,
                     paper_ledger: Path=DEFAULT_PAPER,
                     baseline_ledger: Path=DEFAULT_BASELINE,
                     samples_path: Path | None=DEFAULT_SAMPLES,
                     product_id: str=PRODUCT_ID,
                     max_sessions: int | None=None,
                     max_messages: int | None=None,
                     clock=lambda: datetime.now(timezone.utc),
                     connect=None, sleep=time.sleep,
                     emit=print, reconnect_seconds: int=10,
                     snapshot_timeout_seconds: int=25,
                     status_interval_seconds: int=5) -> dict:
    """Synchronous safe live public WebSocket reader with bounded testing mode.

    The transport never imports or uses Coinbase private SDK, account API,
    or even a credential path. Inject a mock websocket factory for tests.
    """
    if product_id!=PRODUCT_ID:
        raise ValueError("Expected exact BTC futures public market-depth product")
    if max_sessions is not None and (type(max_sessions) is not int or max_sessions<1):
        raise ValueError("Invalid bounded session count")
    if max_messages is not None and (type(max_messages) is not int or max_messages<1):
        raise ValueError("Invalid bounded message limit")
    if not 1<=reconnect_seconds<=120 or not 5<=snapshot_timeout_seconds<=120:
        raise ValueError("Invalid reconnect or snapshot timeout")
    if not 1<=status_interval_seconds<=60:
        raise ValueError("Invalid flow reporting interval")

    if connect is None:
        # websocket-client package; imported ONLY for explicitly launched
        # public research, never at module import in the ordinary 15m bot.
        from websocket import create_connection
        connect=lambda: create_connection(PUBLIC_HOST,timeout=3,enable_multithread=True)

    state=FuturesFlowResearch(product_id=product_id)
    sessions=0
    messages=0
    last_emit=None
    last_error=None
    last_failure=None
    current_stage="CONNECT"
    current_channel="unknown"
    current_sequence=None
    snapshot_confirmed=False
    status_path=Path(status_path)
    last_record=None

    def publish(status):
        nonlocal last_emit,last_record
        result=_status(state,clock=clock,stream_state=status,
                       connection=sessions,observations=messages,
                       last_error_code=last_error,
                       paper_ledger=paper_ledger,
                       baseline_ledger=baseline_ledger)
        if last_failure is not None:
            result["last_sanitized_failure"]=last_failure
        save_status(status_path,result)
        if samples_path is not None:
            append_market_research_sample(samples_path,result)
        last_record=result
        last_emit=clock()
        emit(json.dumps(result,sort_keys=True),flush=True)

    while max_sessions is None or sessions<max_sessions:
        sessions+=1
        state.reset()
        snapshot_confirmed=False
        last_error=None
        last_failure=None
        current_stage="CONNECT"
        current_channel="unknown"
        current_sequence=None
        sock=None
        publish("CONNECTING_PUBLIC_FUTURES_DATA")
        started=clock()
        try:
            sock=connect()
            current_stage="SUBSCRIBE"
            # Each public channel requires its own subscription message.
            # No JWT, API key, trade or order endpoint is ever present.
            for message in subscribe_messages(product_id):
                sock.send(json.dumps(message,separators=(",",":")))
            publish("SUBSCRIBED_AWAITING_EXACT_FUTURES_SNAPSHOT")
            while True:
                current_stage="RECEIVE"
                if (clock()-started).total_seconds()>snapshot_timeout_seconds and not snapshot_confirmed:
                    last_error="FUTURES_SNAPSHOT_NOT_AVAILABLE"
                    publish("UNVERIFIED_CONTRACT_FEED")
                    break
                try:
                    frame=sock.recv()
                except TimeoutError:
                    frame=None
                except Exception as exc:
                    # The websocket-client timeout class is dynamically
                    # imported; distinguish only by class name. Never print
                    # raw exceptions, which may contain untrusted payloads.
                    if type(exc).__name__=="WebSocketTimeoutException":
                        frame=None
                    else:
                        raise
                if frame is not None:
                    if not isinstance(frame,str) or len(frame)>2_000_000:
                        raise ValueError("Invalid public WebSocket frame size")
                    current_stage="DECODE"
                    payload=json.loads(frame)
                    current_channel=payload.get("channel","unknown") if isinstance(payload,dict) else "unknown"
                    current_sequence=payload.get("sequence_num") if isinstance(payload,dict) else None
                    current_stage="INGEST"
                    state.ingest(payload,received_at=clock())
                    messages+=1
                    if state.book.synced:
                        snapshot_confirmed=True
                now=clock()
                if (last_emit is None or (now-last_emit).total_seconds()>=status_interval_seconds):
                    current_stage="PUBLISH"
                    publish("VERIFIED_FUTURES_BOOK_STREAM" if state.inspect(now=now)["depth_status"]=="BOOK_VERIFIED_RESEARCH_ONLY"
                            else "PUBLIC_STREAM_WAITING_FOR_FRESH_FUTURES_DATA")
                if max_messages is not None and messages>=max_messages:
                    current_stage="PUBLISH"
                    publish("BOUNDED_PUBLIC_STREAM_FINISHED")
                    return last_record
            # No verified snapshot => unsupported or absent, NEVER fall
            # back to unrelated BTC-USD spot feed.
        except KeyboardInterrupt:
            publish("STOPPED_BY_OPERATOR")
            raise
        except (ValueError,ConnectionError,OSError,RuntimeError,TypeError,KeyError,sqlite3.Error) as error:
            last_failure=error_classification(error,stage=current_stage,
                                              channel=current_channel,
                                              sequence_num=current_sequence)
            last_error=last_failure["error_code"]
            # Drop all previously accepted quotes/trades as soon as the feed
            # fails. Never publish a stale book as if still independently
            # verified after an exception or disconnection.
            state.reset()
            publish("UNVERIFIED_PUBLIC_FEED_RETRYING")
        finally:
            if sock is not None:
                try:
                    sock.close()
                except Exception:
                    pass
        if max_sessions is None or sessions<max_sessions:
            sleep(reconnect_seconds)
    publish("PUBLIC_FUTURES_PROBE_COMPLETED")
    return last_record


def main() -> int:
    parser=argparse.ArgumentParser(description="ELMS public futures streaming book risk research ONLY")
    parser.add_argument("--status-path",type=Path,default=DEFAULT_STATUS)
    parser.add_argument("--paper-ledger",type=Path,default=DEFAULT_PAPER)
    parser.add_argument("--baseline-ledger",type=Path,default=DEFAULT_BASELINE)
    parser.add_argument("--samples-path",type=Path,default=DEFAULT_SAMPLES)
    parser.add_argument("--max-sessions",type=int,default=None)
    parser.add_argument("--max-messages",type=int,default=None)
    args=parser.parse_args()
    print("ELMS public BTC FUTURES depth/flow research. NO ORDERS, NO CREDENTIALS.",flush=True)
    print("Product:",PRODUCT_ID,"Public endpoint:",PUBLIC_HOST,flush=True)
    try:
        supervise_stream(status_path=args.status_path,
                         paper_ledger=args.paper_ledger,
                         baseline_ledger=args.baseline_ledger,
                         samples_path=args.samples_path,
                         max_sessions=args.max_sessions,max_messages=args.max_messages)
    except KeyboardInterrupt:
        print("Public read-only stream stopped by operator.",flush=True)
    return 0


if __name__=="__main__":
    raise SystemExit(main())
