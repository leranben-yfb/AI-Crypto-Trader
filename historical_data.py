"""Read-only historical BTC futures candle collection with bounded API windows.

Records only Coinbase OHLCV market data, never API credentials or account details.
Queries stop at the last completed candle as of the requested snapshot.
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path

from crypto_market import BAR_SECONDS, COINBASE_GRANULARITY, Bar, PRODUCT_ID, normalize_bars

SCHEMA_VERSION = 1


def fetch_history(client, timeframe: str, *, start: int, end: int, product_id: str = PRODUCT_ID,
                  page_bars: int = 200) -> list[Bar]:
    if timeframe not in COINBASE_GRANULARITY:
        raise ValueError("Unsupported timeframe")
    step = BAR_SECONDS[timeframe]
    if start % step or end % step or end <= start:
        raise ValueError("Window must align to positive completed-bar boundaries")
    if not 50 <= page_bars <= 300:
        raise ValueError("Invalid page size")
    rows = {}
    cursor = start
    while cursor < end:
        until = min(end, cursor + step * page_bars)
        response = client.get_candles(product_id=product_id, start=str(cursor),
                                      end=str(until),
                                      granularity=COINBASE_GRANULARITY[timeframe],
                                      limit=page_bars)
        # Parse and validate each page independently, then check duplicates
        # across pages. Coinbase may return candles at the end boundary.
        for bar in normalize_bars(response, step, now=end):
            if not start <= bar.start < end:
                continue
            previous = rows.get(bar.start)
            if previous is not None and previous != bar:
                raise ValueError("Conflicting historical candle across pages")
            rows[bar.start] = bar
        cursor = until
    return [rows[key] for key in sorted(rows)]


def collect_history(client, *, as_of: int, days: int = 7,
                    product_id: str = PRODUCT_ID) -> dict:
    if not 1 <= days <= 21:
        raise ValueError("Research window must be 1-21 days")
    windows = {"15m": days + 3, "1h": days + 5,
               "4h": days + 18, "1d": days + 100}
    collected = {}
    for tf, lookback_days in windows.items():
        step = BAR_SECONDS[tf]
        end = as_of - as_of % step
        start = end - (lookback_days * 86400 // step) * step
        bars = fetch_history(client, tf, start=start, end=end, product_id=product_id)
        collected[tf] = [
            {"start": bar.start, "open": str(bar.open), "high": str(bar.high),
             "low": str(bar.low), "close": str(bar.close), "volume": str(bar.volume)}
            for bar in bars
        ]
    return {"schema": SCHEMA_VERSION, "product_id": product_id,
            "as_of_utc": datetime.fromtimestamp(as_of, tz=timezone.utc).isoformat(),
            "research_days": days, "timeframes": collected,
            "warning": "Read-only market history, not as-of historical macro vintages or proof of tradability."}


def save_history(payload: dict, path: Path) -> None:
    path = Path(path)
    if payload.get("schema") != SCHEMA_VERSION:
        raise ValueError("Unsupported history schema")
    path.parent.mkdir(parents=True, exist_ok=True)
    # Atomic replace; do not leak a partial history file on interruption.
    temporary = path.with_suffix(path.suffix + ".tmp")
    try:
        with temporary.open("w", encoding="utf-8") as stream:
            json.dump(payload, stream, separators=(",", ":"))
            stream.flush()
            os.fsync(stream.fileno())
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def load_history(path: Path) -> dict:
    obj = json.loads(Path(path).read_text(encoding="utf-8"))
    if obj.get("schema") != SCHEMA_VERSION or obj.get("product_id") != PRODUCT_ID:
        raise ValueError("Unexpected dataset schema or product")
    for tf in BAR_SECONDS:
        if tf not in obj.get("timeframes", {}):
            raise ValueError("Missing timeframe")
    return obj
