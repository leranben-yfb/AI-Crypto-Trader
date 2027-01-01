"""Offline descriptive BTC 4h/1h/15m alignment evidence from SAVED observations.

This is not a candidate generator, and does not recompute signals using later
candles. Only genuinely saved shadow decisions count. A nearly aligned trend
is NOT a trade: daily trend, momentum, ATR, geometry and risk constraints may
still forbid even a hypothetical entry. Never grants exchange authority.
"""
from __future__ import annotations

from collections import Counter
from pathlib import Path

from research_fingerprint import research_source_fingerprint
from shadow_journal import load_journal

TF = ("15m", "1h", "4h", "1d")
ACTIONS = {"FLAT", "WATCH_LONG", "WATCH_SHORT"}
DIRECTIONS = {"BULL", "BEAR", "MIXED"}


def _zero_bucket() -> dict:
    return {
        "total_recorded_decisions": 0,
        "complete_trend_diagnostics": 0,
        "unknown_trend_diagnostics": 0,
        "dominant_4h_bull": 0,
        "dominant_4h_bear": 0,
        "dominant_4h_mixed": 0,
        "both_1h_15m_align_with_4h": 0,
        "exactly_one_of_1h_15m_aligns": 0,
        "neither_1h_nor_15m_aligns": 0,
        "only_1h_confirms_4h": 0,
        "only_15m_confirms_4h": 0,
        "daily_opposes_4h": 0,
        "trend_stage_aligned_but_flat": 0,
        "actual_recorded_watch_signals": 0,
    }


def _consume(bucket: dict, row: dict) -> None:
    bucket["total_recorded_decisions"] += 1
    action=row.get("action")
    if action not in ACTIONS or row.get("research_only") is not True:
        raise ValueError("Not an observed research-only BTC decision")
    if action in ("WATCH_LONG", "WATCH_SHORT"):
        bucket["actual_recorded_watch_signals"] += 1

    trends=row.get("observed_trends")
    if trends is None:
        bucket["unknown_trend_diagnostics"] += 1
        return
    if not isinstance(trends,dict) or any(trends.get(k) not in DIRECTIONS for k in TF):
        raise ValueError("Invalid observed trend diagnostics")
    bucket["complete_trend_diagnostics"] += 1
    main=trends["4h"]
    bucket["dominant_4h_"+main.lower()] += 1
    if main=="MIXED":
        # No valid 4h direction to compare with 1h/15m.
        return
    hourly=trends["1h"]==main
    tactical=trends["15m"]==main
    if hourly and tactical:
        bucket["both_1h_15m_align_with_4h"] += 1
        if action=="FLAT":
            bucket["trend_stage_aligned_but_flat"] += 1
    elif hourly:
        bucket["exactly_one_of_1h_15m_aligns"] += 1
        bucket["only_1h_confirms_4h"] += 1
    elif tactical:
        bucket["exactly_one_of_1h_15m_aligns"] += 1
        bucket["only_15m_confirms_4h"] += 1
    else:
        bucket["neither_1h_nor_15m_aligns"] += 1
    if trends["1d"] not in (main,"MIXED"):
        bucket["daily_opposes_4h"] += 1


def summarize_observed_alignment(journal_path: Path) -> dict:
    """Conservative descriptive trend-stage counts; never infer a missed trade."""
    current_sha=research_source_fingerprint()
    all_time=_zero_bucket()
    current=_zero_bucket()
    for row in load_journal(journal_path)["entries"]:
        _consume(all_time,row)
        if row.get("research_source_sha256")==current_sha:
            _consume(current,row)
    return {
        "mode":"OBSERVED_BTC_TREND_GATE_DIAGNOSTIC_ONLY",
        "trade_authorized":False,
        "current_source_sha256":current_sha,
        "all_time":all_time,
        "current_code":current,
        "interpretation":[
            "Trend-stage agreement is not a live or paper entry: ATR, momentum, daily bias, fees, sizing and data-quality constraints can block it.",
            "A 4-hour MIXED trend has no unambiguous main direction; those observations are counted separately, not as a near-miss.",
            "The source is the actually saved shadow observation, not a reconstructed candle or a backfilled missed WATCH.",
            "Unknown legacy trend data are not guessed and old model versions are not counted as current."
        ]
    }
