"""Append-only, local research archive of ACTUALLY fetched BTC futures OHLC.

No Coinbase connection, account data, trade APIs or paper-position writes.
Overlapping candles must agree on normalized price/volume values. Unexpected
revisions fail closed, never silently overwrite historical observations.
SQLite changes for one source checkpoint commit atomically.
"""
from __future__ import annotations

import sqlite3
from decimal import Decimal
from pathlib import Path

from crypto_market import BAR_SECONDS, PRODUCT_ID
from historical_backtest import decode


def ingest_market_checkpoint(history: dict, *, archive_path: Path) -> dict:
    if history.get("product_id") != PRODUCT_ID:
        raise ValueError("Unexpected BTC contract")
    frames = decode(history)
    path = Path(archive_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(str(path), isolation_level=None, timeout=5)
    try:
        db.execute("PRAGMA busy_timeout=5000")
        db.execute("PRAGMA journal_mode=WAL")
        db.execute("PRAGMA synchronous=FULL")
        db.execute("""CREATE TABLE IF NOT EXISTS market_candles (
            timeframe TEXT NOT NULL,
            bar_start INTEGER NOT NULL,
            open TEXT NOT NULL,
            high TEXT NOT NULL,
            low TEXT NOT NULL,
            close TEXT NOT NULL,
            volume TEXT NOT NULL,
            PRIMARY KEY(timeframe,bar_start)
        )""")
        db.execute("BEGIN IMMEDIATE")
        try:
            inserted = {}
            for tf in BAR_SECONDS:
                step = BAR_SECONDS[tf]
                count = 0
                for bar in frames[tf]:
                    if bar.start % step:
                        raise ValueError("Misaligned market history candle")
                    values = tuple(str(getattr(bar, key)) for key in
                                   ("open", "high", "low", "close", "volume"))
                    old = db.execute(
                        """SELECT open,high,low,close,volume FROM market_candles
                           WHERE timeframe=? AND bar_start=?""",
                        (tf, bar.start)
                    ).fetchone()
                    if old is not None:
                        if tuple(Decimal(x) for x in old) != tuple(Decimal(x) for x in values):
                            raise ValueError("Conflicting overlapping market candle")
                        continue
                    db.execute(
                        """INSERT INTO market_candles
                           (timeframe,bar_start,open,high,low,close,volume)
                           VALUES (?,?,?,?,?,?,?)""", (tf, bar.start, *values)
                    )
                    count += 1
                inserted[tf] = count
            db.execute("COMMIT")
        except Exception:
            if db.in_transaction:
                db.execute("ROLLBACK")
            raise
        counts = {}
        for tf in BAR_SECONDS:
            count, first, last = db.execute(
                """SELECT COUNT(*),MIN(bar_start),MAX(bar_start)
                   FROM market_candles WHERE timeframe=?""", (tf,)
            ).fetchone()
            counts[tf] = {"saved_candles": count,
                          "first_bar_start_unix": first,
                          "last_bar_start_unix": last}
        recent = [row[0] for row in db.execute(
            """SELECT bar_start FROM market_candles WHERE timeframe='15m'
               ORDER BY bar_start DESC"""
        )]
        contiguous = 0
        for i, current in enumerate(recent):
            if i > 0 and recent[i - 1] - current != 900:
                break
            contiguous += 1
        missing = sum(max(0, (newer - older) // 900 - 1)
                      for newer, older in zip(recent, recent[1:]))
        return {
            "mode": "LOCAL_RESEARCH_MARKET_ARCHIVE",
            "saved_checkpoint_as_of_utc": history["as_of_utc"],
            "new_candles": inserted,
            "timeframe_coverage": counts,
            "latest_contiguous_15m_candles": contiguous,
            "historical_missing_15m_candles_between_saved_records": missing,
            "warning": "Only genuinely collected, validated OHLC. Missing candles remain unknown. Append-only archive is not an untouched holdout or proof of trading edge."
        }
    finally:
        db.close()
