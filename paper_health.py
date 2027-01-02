"""Read-only inspection of the local hypothetical BTC paper-account state.

Never opens a writable SQLite handle and never contacts Coinbase. Health is
a *snapshot*, not proof that a monitor process is alive or that the exchange
has any actual position.
"""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote

from persistent_paper import _load
from shadow_status import summarize as shadow_summary
from paper_heartbeat import inspect_heartbeat
from paper_candle_schedule import candle_schedule


def _utc(ts: int) -> str:
    return datetime.fromtimestamp(ts, timezone.utc).isoformat()


def local_health(ledger_path: Path, journal_path: Path, *,
                 now: datetime | None = None, max_lag_bars: int = 2,
                 heartbeat_path: Path | None = None) -> dict:
    if not 1 <= max_lag_bars <= 96:
        raise ValueError("Invalid stale-data threshold")
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None or now.utcoffset().total_seconds() != 0:
        raise ValueError("Inspection clock must use UTC")
    heartbeat = inspect_heartbeat(heartbeat_path, now=now) if heartbeat_path is not None else None
    path = Path(ledger_path)
    if not path.is_file():
        return {"mode": "LOCAL_PAPER_INSPECTION_ONLY", "status": "NOT_INITIALIZED",
                "ledger_exists": False, "paper": None,
                "monitor_heartbeat": heartbeat,
                "expected_candle": candle_schedule(None, now=now),
                "shadow": shadow_summary(journal_path, now=now),
                "notice": "No paper ledger found; this does not indicate a live broker account."}
    # URI mode=ro prevents schema writes and creating an empty database.
    uri = "file:" + quote(str(path.resolve()).replace("\\", "/"), safe="/:") + "?mode=ro"
    db = sqlite3.connect(uri, uri=True, timeout=3)
    try:
        row = db.execute("SELECT state FROM account WHERE id=1").fetchone()
        if row is None:
            raise ValueError("Missing durable paper-account record")
        sim, eligible = _load(row[0])
        events = db.execute("SELECT kind, COUNT(*) FROM events GROUP BY kind").fetchall()
    finally:
        db.close()

    watermark = sim.last_bar_start
    last_closed = watermark + 900 if watermark is not None else None
    age = (now.timestamp() - last_closed) if last_closed is not None else None
    if age is not None and age < -900:
        raise ValueError("Paper candle watermark is in the future")
    status = ("NO_CANDLES" if watermark is None else
              "STALE_CANDLES" if age > max_lag_bars * 900 else
              "RECENT_CANDLES")
    return {
        "mode": "LOCAL_PAPER_INSPECTION_ONLY",
        "status": status,
        "ledger_exists": True,
        "monitor_heartbeat": heartbeat,
        "expected_candle": candle_schedule(last_closed, now=now),
        "paper": {
            "hypothetical_account": sim.summary(),
            "last_processed_bar_start_utc": _utc(watermark) if watermark is not None else None,
            "last_processed_close_utc": _utc(last_closed) if last_closed is not None else None,
            "seconds_since_processed_close": round(age) if age is not None else None,
            "pending_paper_eligible_start_utc": _utc(eligible) if eligible is not None else None,
            "event_counts": dict(events),
        },
        "shadow": shadow_summary(journal_path, now=now),
        "notice": "Inspection cannot prove monitor uptime, exchange fills, genuine stops, or live positions."
    }
