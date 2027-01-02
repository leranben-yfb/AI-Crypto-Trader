"""Append-only PUBLIC futures order-flow research samples, offline SQLite.

Only explicitly whitelisted derived public market and research risk status
fields are retained. No raw websocket payloads, trade IDs, user identifiers,
credentials, live broker actions, or simulated position mutations. A restart
appends new independently observed samples; no forged historical timestamps.
"""
from __future__ import annotations
import json
import sqlite3
from pathlib import Path

from crypto_market import PRODUCT_ID


ALLOWED_KEYS=(
    "updated_at_utc","stream_state","depth_status",
    "status","spread_bps","best_bid","best_ask",
    "top_n_book_quantity_imbalance",
    "executed_flow_imbalance_unverified_units",
    "recent_public_trade_count","public_trade_update_count",
    "book_event_age_seconds",
    "session_connection_attempts",
    "processed_public_ws_envelopes",
    "last_error_code",
)

def append_market_research_sample(path: Path, record: dict) -> None:
    if (not isinstance(record,dict)
            or record.get("mode")!="LIVE_FUTURES_ORDER_FLOW_RESEARCH_ONLY"
            or record.get("market_data_product_id")!=PRODUCT_ID
            or record.get("trade_authorized") is not False):
        raise ValueError("Untrusted futures research sample")
    snapshot={k:record[k] for k in ALLOWED_KEYS if k in record}
    position=record.get("open_paper_position_flow_risk") or {}
    if not isinstance(position,dict) or position.get("trade_authorized") is not False:
        raise ValueError("Unsafe stream-derived paper risk snapshot")
    flags=position.get("risk_flags",[])
    if not isinstance(flags,list) or any(not isinstance(x,str) or len(x)>100 for x in flags):
        raise ValueError("Invalid stream risk flags")
    snapshot["paper_risk_flags"]=flags
    snapshot["paper_side"]=position.get("position_side") if position.get("position_side") in ("LONG","SHORT") else None
    snapshot["paper_risk_status"]=position.get("status")
    baseline=record.get("original_fixed_paper_flow_risk") or {}
    if baseline:
        if (not isinstance(baseline,dict) or
                baseline.get("trade_authorized") is not False or
                baseline.get("stop_adjustment_authorized") is not False):
            raise ValueError("Unsafe original paper flow risk overlay")
        original_flags=baseline.get("risk_flags",[])
        if not isinstance(original_flags,list) or any(not isinstance(v,str) or len(v)>100 for v in original_flags):
            raise ValueError("Invalid original position risk flags")
        snapshot["original_paper_risk_flags"]=original_flags
        snapshot["original_paper_side"]=(baseline.get("position_side")
                                          if baseline.get("position_side") in ("LONG","SHORT") else None)
        snapshot["original_paper_risk_status"]=baseline.get("status")
    snapshot["market_data_product_id"]=PRODUCT_ID
    snapshot["trade_authorized"]=False

    path=Path(path)
    path.parent.mkdir(parents=True,exist_ok=True)
    db=sqlite3.connect(str(path),timeout=3,isolation_level=None)
    try:
        db.execute("PRAGMA busy_timeout=3000")
        db.execute("PRAGMA journal_mode=WAL")
        db.execute("PRAGMA synchronous=FULL")
        db.execute("""CREATE TABLE IF NOT EXISTS public_futures_samples(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            observed_at_utc TEXT NOT NULL,
            product_id TEXT NOT NULL,
            stream_state TEXT NOT NULL,
            summary_json TEXT NOT NULL
        )""")
        db.execute("BEGIN IMMEDIATE")
        try:
            db.execute("""INSERT INTO public_futures_samples(
                         observed_at_utc,product_id,stream_state,summary_json)
                         VALUES(?,?,?,?)""",
                       (record["updated_at_utc"],PRODUCT_ID,
                        str(record.get("stream_state","UNKNOWN")),
                        json.dumps(snapshot,sort_keys=True,separators=(",",":"))))
            db.execute("COMMIT")
        except Exception:
            if db.in_transaction:
                db.execute("ROLLBACK")
            raise
    finally:
        db.close()


def inspect_sample_archive(path: Path) -> dict:
    path=Path(path)
    base={"mode":"PUBLIC_FUTURES_FLOW_SAMPLE_ARCHIVE_READ_ONLY",
          "trade_authorized":False}
    if not path.is_file():
        return {**base,"status":"NO_REAL_SAMPLES","samples":0}
    from urllib.parse import quote
    uri="file:"+quote(str(path.resolve()).replace("\\","/"),safe="/:")+"?mode=ro"
    db=sqlite3.connect(uri,uri=True,timeout=3)
    try:
        db.execute("BEGIN")
        count,first,last=db.execute("""SELECT COUNT(*),MIN(observed_at_utc),
                                      MAX(observed_at_utc)
                                      FROM public_futures_samples""").fetchone()
        valid=db.execute("""SELECT COUNT(*) FROM public_futures_samples
              WHERE product_id=? AND stream_state='VERIFIED_FUTURES_BOOK_STREAM'""",
              (PRODUCT_ID,)).fetchone()[0]
        db.execute("COMMIT")
    finally:
        db.close()
    return {**base,"status":"REAL_PUBLIC_FUTURES_FLOW_SAMPLES_RECORDED",
            "samples":count,
            "verified_stream_samples":valid,
            "first_sample_utc":first,"latest_sample_utc":last,
            "notice":"Only actual live public stream observations; snapshots NOT proof of profitable trading."}
