"""Known, explicitly dated Coinbase Derivatives BTC research closure.

This is NOT an inferred recurring trading calendar. Only exchange-confirmed
intervals may be represented, never interpolated as tradable candles.
Source: Coinbase Derivatives status scheduled Thursday maintenance Dec 31 2026,
22:00-23:00 UTC, New Year's holiday shift (Market Notice 26-45).
"""
from __future__ import annotations

from datetime import datetime, timezone

CONFIRMED_CLOSED_UTC = (
    (datetime(2026,12,31,22,0,tzinfo=timezone.utc),
     datetime(2026,12,31,23,0,tzinfo=timezone.utc)),
)


def is_confirmed_closed_at(clock: datetime) -> bool:
    if not isinstance(clock,datetime) or clock.tzinfo is None or clock.utcoffset()!=timezone.utc.utcoffset(clock):
        raise ValueError("Venue closure check requires timezone-aware UTC")
    return any(start <= clock < end for start,end in CONFIRMED_CLOSED_UTC)


def is_confirmed_closed_candle_start(start_unix: int) -> bool:
    if type(start_unix) is not int or start_unix < 0 or start_unix % 900:
        raise ValueError("Venue closed candle start must align to UTC 15m")
    return is_confirmed_closed_at(datetime.fromtimestamp(start_unix,timezone.utc))


def confirms_entire_missing_span(previous_bar_start: int, next_bar_start: int) -> bool:
    """Only an exact recorded session-close interval can explain EVERY gap bar."""
    if any(type(x) is not int or x < 0 or x % 900 for x in (previous_bar_start,next_bar_start)):
        raise ValueError("Invalid UTC 15m interval boundaries")
    if next_bar_start <= previous_bar_start + 900:
        return False
    gap=range(previous_bar_start+900,next_bar_start,900)
    return all(is_confirmed_closed_candle_start(t) for t in gap)


def confirmed_gap_periods(previous_bar_start: int, next_bar_start: int) -> int:
    if not confirms_entire_missing_span(previous_bar_start,next_bar_start):
        raise ValueError("Not a fully verified exchange-closed candle interval")
    return (next_bar_start-previous_bar_start)//900-1


def confirms_missing_trading_bars(previous_bar_start: int,
                                  next_bar_start: int,
                                  interval_seconds: int) -> bool:
    """A higher-timeframe missing bar is acceptable ONLY if the ENTIRE bar
    lies inside an explicitly confirmed venue closure. No OHLC is created."""
    if type(interval_seconds) is not int or interval_seconds not in (900,3600,14400,86400):
        raise ValueError("Unexpected market indicator timeframe")
    if (any(type(t) is not int or t < 0 or t % interval_seconds
            for t in (previous_bar_start,next_bar_start))
            or next_bar_start <= previous_bar_start+interval_seconds):
        return False
    for missing in range(previous_bar_start+interval_seconds,
                         next_bar_start, interval_seconds):
        begin=datetime.fromtimestamp(missing,timezone.utc)
        end=datetime.fromtimestamp(missing+interval_seconds,timezone.utc)
        if not any(start <= begin and end <= stop for start,stop in CONFIRMED_CLOSED_UTC):
            return False
    return True
