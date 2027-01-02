"""Export actual accumulated BTC research candles for an OFFLINE long-window replay.

Source is the append-only market_archive SQLite database, opened READ ONLY.
No gap is filled, no earlier daily/4h bar is invented, and unavailable
historical warmup fails rather than producing deceptively flat backtests.
"""
from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote

from crypto_market import BAR_SECONDS, PRODUCT_ID, latest_contiguous_bars
from historical_backtest import decode

WARMUP_DAYS = {"15m": 3, "1h": 5, "4h": 18, "1d": 100}


def archive_history(archive_path: Path, *, research_days: int = 7,
                    as_of_utc: str | None = None) -> dict:
    if type(research_days) is not int or not 1 <= research_days <= 90:
        raise ValueError("Archive research window must be 1-90 days")
    archive_path = Path(archive_path)
    if not archive_path.is_file():
        raise ValueError("Market archive not initialized")
    uri = "file:" + quote(str(archive_path.resolve()).replace("\\", "/"), safe="/:") + "?mode=ro"
    db = sqlite3.connect(uri, uri=True, timeout=5)
    try:
        if as_of_utc is None:
            newest = db.execute(
                "SELECT MAX(bar_start) FROM market_candles WHERE timeframe='15m'"
            ).fetchone()[0]
            if newest is None:
                raise ValueError("Market archive has no completed 15m candles")
            as_of = newest + 900
        else:
            clock = datetime.fromisoformat(as_of_utc.replace("Z", "+00:00"))
            if clock.tzinfo is None or clock.utcoffset().total_seconds() != 0:
                raise ValueError("Archive evaluation requires UTC reference")
            as_of = int(clock.timestamp())
        if as_of <= 0 or as_of % 900:
            raise ValueError("As-of timestamp must align to a 15m close")
        window_start = as_of - 86400 * research_days
        frames = {}
        for tf, seconds in BAR_SECONDS.items():
            start = window_start - WARMUP_DAYS[tf] * 86400
            rows = db.execute(
                """SELECT bar_start,open,high,low,close,volume
                   FROM market_candles
                   WHERE timeframe=? AND bar_start>=?
                     AND bar_start+?<=?
                   ORDER BY bar_start""",
                (tf, start, seconds, as_of)
            ).fetchall()
            frames[tf] = [
                {"start":str(row[0]),"open":row[1],"high":row[2],
                 "low":row[3],"close":row[4],"volume":row[5]}
                for row in rows
            ]
    finally:
        db.close()

    output = {
        "schema": 1, "product_id": PRODUCT_ID, "research_days": research_days,
        "as_of_utc": datetime.fromtimestamp(as_of, timezone.utc).isoformat(),
        "timeframes": frames,
        "warning": "Offline observed OHLC archive replay, not fresh exchange quotes or an independent untouched OOS dataset."
    }
    decoded = decode(output)
    execution = [b for b in decoded["15m"] if window_start <= b.start < as_of]
    if len(execution) != research_days * 96:
        raise ValueError("Required historical 15m execution window is incomplete")
    if any(b.start != window_start + i*900 for i,b in enumerate(execution)):
        raise ValueError("Required historical 15m execution candle missing")
    # All four timeframes must have real contiguous indicators available
    # at the FIRST decision's close, not only later in the study.
    first_decision_close = window_start + 900
    for tf, seconds in BAR_SECONDS.items():
        eligible = [b for b in decoded[tf] if b.start + seconds <= first_decision_close]
        if len(latest_contiguous_bars(eligible, seconds)) < 51:
            raise ValueError(f"Insufficient contiguous archived {tf} indicator warmup")
    return output
