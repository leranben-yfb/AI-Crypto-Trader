"""Local inspection of BTC shadow research progress. Offline, read-only.

No Coinbase SDK, key file, or trading API access. State is only research
observations, never real or simulated fills.
"""
from __future__ import annotations

from datetime import datetime, timezone

from shadow_journal import load_journal


def summarize(path, *, now: datetime | None = None) -> dict:
    data = load_journal(path)
    records = data["entries"]
    count = len(records)
    actions = {"FLAT": 0, "WATCH_LONG": 0, "WATCH_SHORT": 0}
    missing_periods = 0
    legacy = 0
    previous = None
    last_observed = None
    current_contiguous_streak = 0
    longest_contiguous_streak = 0
    for row in records:
        ts = int(row["bar_close_unix"])
        if previous is not None:
            if ts <= previous or (ts - previous) % 900:
                raise ValueError("Invalid journal chronology")
            gap = (ts - previous)//900 - 1
            missing_periods += gap
            current_contiguous_streak = 1 if gap else current_contiguous_streak + 1
        else:
            current_contiguous_streak = 1
        longest_contiguous_streak = max(longest_contiguous_streak, current_contiguous_streak)
        previous = ts
        action = row.get("action")
        if action not in actions:
            raise ValueError("Unknown research action")
        actions[action] += 1
        if not row.get("observed_utc"):
            legacy += 1
        else:
            date = datetime.fromisoformat(row["observed_utc"].replace("Z", "+00:00"))
            if date.tzinfo is None or date.utcoffset().total_seconds() != 0:
                raise ValueError("Non-UTC observation time")
            if date.timestamp() < ts:
                raise ValueError("Observation predates candle close")
            last_observed = date
    clock = now or datetime.now(timezone.utc)
    if clock.tzinfo is None:
        raise ValueError("UTC clock required")
    latest_close = records[-1]["bar_close_utc"] if records else None
    lag_seconds = (clock - last_observed).total_seconds() if last_observed else None
    return {
        "mode": "READ_ONLY_SHADOW_STATUS",
        "total_observations": count,
        "actions": actions,
        "missed_15m_observation_periods": missing_periods,
        # Cumulative history is preserved; recent clean operation is measured
        # by the current streak, not erased or made permanently unattainable.
        "latest_contiguous_observed_15m_candles": current_contiguous_streak,
        "longest_contiguous_observed_15m_candles": longest_contiguous_streak,
        "legacy_without_observed_timestamp": legacy,
        "last_candle_close_utc": latest_close,
        "last_observed_utc": last_observed.isoformat() if last_observed else None,
        "seconds_since_last_observation": round(lag_seconds) if lag_seconds is not None else None,
        "warning": "Missed periods count gaps BETWEEN recorded candles only; with one entry uptime and earlier gaps are unknown. Missing scans never imply FLAT. No real positions."
    }
