"""Expected 15-minute research candle cadence vs locally persisted watermark.

This uses a UTC calendar schedule ONLY. It does not know Coinbase futures
trading sessions, exchange outages, maintenance, or contract halts. In such
cases "behind" requires data investigation; it does not authorize trading.
"""
from __future__ import annotations

from datetime import datetime, timezone

PERIOD=900

def candle_schedule(last_processed_close: int | None, *,
                    now: datetime | None = None, grace_seconds: int = 120) -> dict:
    if not isinstance(grace_seconds, int) or not 0 <= grace_seconds < PERIOD:
        raise ValueError("Invalid candle publication grace")
    clock=now or datetime.now(timezone.utc)
    if clock.tzinfo is None or clock.utcoffset().total_seconds()!=0:
        raise ValueError("UTC clock required")
    timestamp=int(clock.timestamp())
    latest_expected=timestamp // PERIOD * PERIOD
    seconds_after_boundary=timestamp-latest_expected
    if last_processed_close is None:
        status="NOT_STARTED"
        behind=None
    else:
        if not isinstance(last_processed_close, int) or last_processed_close % PERIOD:
            raise ValueError("Last close must align with 15m candle")
        if last_processed_close > latest_expected:
            raise ValueError("Paper watermark is ahead of the UTC candle boundary")
        behind=(latest_expected-last_processed_close)//PERIOD
        status=("UP_TO_DATE" if behind == 0 else
                "CLOSE_WITHIN_GRACE" if behind == 1 and seconds_after_boundary <= grace_seconds else
                "CANDLE_BEHIND")
    return {
        "status":status,
        "expected_15m_close_utc":datetime.fromtimestamp(latest_expected,timezone.utc).isoformat(),
        "candles_behind_expected_boundary":behind,
        "seconds_since_utc_boundary":seconds_after_boundary,
        "grace_seconds":grace_seconds,
        "warning":"UTC 15m cadence is not a venue-hours/market-open calendar or proof Coinbase published a tradable candle."
    }
