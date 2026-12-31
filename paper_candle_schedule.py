"""Expected 15-minute research candle cadence vs locally persisted watermark.

Uses the explicitly confirmed 2026-12-31 holiday maintenance, otherwise
UTC 15m cadence. Unknown venue closures still report overdue data and
NEVER turn into fake market observations or trading permissions.
"""
from __future__ import annotations

from datetime import datetime, timezone
from venue_calendar import CONFIRMED_CLOSED_UTC

PERIOD=900

def candle_schedule(last_processed_close: int | None, *,
                    now: datetime | None = None, grace_seconds: int = 120) -> dict:
    if not isinstance(grace_seconds, int) or not 0 <= grace_seconds < PERIOD:
        raise ValueError("Invalid candle publication grace")
    clock=now or datetime.now(timezone.utc)
    if clock.tzinfo is None or clock.utcoffset().total_seconds()!=0:
        raise ValueError("UTC clock required")
    timestamp=int(clock.timestamp())
    utc_boundary=timestamp // PERIOD * PERIOD
    latest_expected=utc_boundary
    during_verified_closure=False
    for start,end in CONFIRMED_CLOSED_UTC:
        open_ts=int(start.timestamp())
        close_ts=int(end.timestamp())
        # Even just after reopening, the FIRST tradable candle hasn't
        # completed until a full 15 minutes after market reopens.
        if open_ts <= timestamp < close_ts+PERIOD:
            during_verified_closure=timestamp < close_ts
            latest_expected=open_ts
            break
    seconds_after_boundary=timestamp-utc_boundary
    if last_processed_close is None:
        status="NOT_STARTED"
        behind=None
    else:
        if not isinstance(last_processed_close, int) or last_processed_close % PERIOD:
            raise ValueError("Last close must align with 15m candle")
        if last_processed_close > latest_expected:
            raise ValueError("Paper watermark is ahead of the UTC candle boundary")
        behind=(latest_expected-last_processed_close)//PERIOD
        # Subtract only the exact, officially nontradable completed slots.
        # Constant bounded work regardless of how old a paper watermark is.
        for start,end in CONFIRMED_CLOSED_UTC:
            for bar_start in range(int(start.timestamp()),
                                   int(end.timestamp()),PERIOD):
                if last_processed_close < bar_start+PERIOD <= latest_expected:
                    behind-=1
        status=("CANDLE_BEHIND" if behind > 0 and
                not (behind == 1 and seconds_after_boundary <= grace_seconds) else
                "CLOSE_WITHIN_GRACE" if behind == 1 else
                "VENUE_CLOSED_SCHEDULED" if during_verified_closure else
                "UP_TO_DATE")
    return {
        "status":status,
        "expected_15m_close_utc":datetime.fromtimestamp(latest_expected,timezone.utc).isoformat(),
        "candles_behind_expected_boundary":behind,
        "seconds_since_utc_boundary":seconds_after_boundary,
        "grace_seconds":grace_seconds,
        "warning":"Only a specifically verified CDE holiday closure is excluded from expected candles. Unannounced venue hours/outages remain unknown; no actual tradable candle can be inferred."
    }
