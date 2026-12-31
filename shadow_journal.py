"""Restart-safe, read-only shadow decision journal.

Records at most one research decision per *closed 15-minute candle* in a
local JSON file. Does NOT maintain a paper account or submit orders.
There are intentionally no exchange/SDK imports here.
"""
from __future__ import annotations

import json
import os
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from research_signals import evaluate
from research_fingerprint import research_source_fingerprint

SCHEMA = 1
# Capture once when the monitor imports its research code. Reading the
# working-tree files on every scan would falsely attribute NEW source to an
# already running process after a user pulled GitHub updates.
ACTIVE_RESEARCH_SOURCE_SHA256 = research_source_fingerprint()


@contextmanager
def exclusive_lock(path: Path):
    """Fail closed if another process owns the journal or a crashed lock remains."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    lock = path.with_suffix(path.suffix + ".lock")
    fd = os.open(str(lock), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write("Research process lock; remove only when no process is running.\n")
        yield
    finally:
        lock.unlink(missing_ok=True)


def load_journal(path: Path) -> dict:
    if not Path(path).exists():
        return {"schema": SCHEMA, "entries": []}
    obj = json.loads(Path(path).read_text(encoding="utf-8"))
    if obj.get("schema") != SCHEMA or not isinstance(obj.get("entries"), list):
        raise ValueError("Unrecognized shadow journal schema")
    entries = obj["entries"]
    timestamps = [int(x["bar_close_unix"]) for x in entries]
    if timestamps != sorted(set(timestamps)):
        raise ValueError("Out-of-order or duplicated decision journal")
    return obj


def record_snapshot(path: Path, snapshot: dict) -> dict:
    """Persist one decision for the latest completed 15m candle, idempotently."""
    if snapshot.get("mode") != "READ_ONLY_RESEARCH":
        raise ValueError("Not a read-only research snapshot")
    frame = snapshot.get("timeframes", {}).get("15m", {})
    quality = frame.get("quality") or {}
    close = quality.get("last_close_utc")
    if not close:
        raise ValueError("No completed 15m candle")
    dt = datetime.fromisoformat(str(close).replace("Z", "+00:00"))
    if dt.tzinfo is None or dt.utcoffset().total_seconds() != 0:
        raise ValueError("Candle end timestamp must be UTC")
    ts = int(dt.timestamp())
    if ts % 900:
        raise ValueError("Unaligned 15m candle timestamp")
    if not quality.get("ok") or not snapshot.get("data_usable_for_research"):
        raise ValueError("Refusing to journal a trading candidate with stale or incomplete market data")
    decision = evaluate(snapshot)
    if decision.get("trade_authorized") is not False:
        raise ValueError("Unexpected trading authority in research model")
    observed = datetime.now(timezone.utc)
    if observed < dt:
        raise ValueError("Observation clock precedes completed candle")
    trend_state = {
        tf: (snapshot["timeframes"].get(tf, {}).get("metrics") or {}).get("trend")
        for tf in ("15m", "1h", "4h", "1d")
    }
    complete_trends = all(trend in ("BULL", "BEAR", "MIXED")
                          for trend in trend_state.values())
    entry = {
        "bar_close_unix": ts,
        "bar_close_utc": dt.isoformat(),
        # Preserve the real observation time. A research signal detected AFTER
        # candle close must not be back-filled at an earlier candle open.
        "observed_utc": observed.isoformat(),
        "observation_lag_seconds": round((observed - dt).total_seconds(), 3),
        "model": decision["model"],
        "research_source_sha256": ACTIVE_RESEARCH_SOURCE_SHA256,
        "action": decision["action"],
        "reasons": decision["reasons"],
        "research_only": True,
        # Diagnostic only: preserve the exact observed trend state that led
        # to FLAT/WATCH. This does not affect the existing trading decision.
        "observed_trends": trend_state if complete_trends else None,
        "hypothetical_setup": {
            key: decision[key] for key in (
                "reference_price", "hypothetical_stop", "hypothetical_target",
                "hypothetical_reward_risk"
            ) if key in decision
        },
    }
    path = Path(path)
    with exclusive_lock(path):
        data = load_journal(path)
        events = data["entries"]
        if events and ts < int(events[-1]["bar_close_unix"]):
            raise ValueError("Out-of-order market snapshot; journal unchanged")
        if events and ts == int(events[-1]["bar_close_unix"]):
            if any(entry[k] != events[-1].get(k) for k in ("model", "action", "reasons", "hypothetical_setup")):
                raise ValueError("Conflicting decisions for the same candle")
            return {"status": "ALREADY_RECORDED", "entry": events[-1], "total_entries": len(events)}
        # Explicitly record missed observation periods. They are UNKNOWN,
        # never reconstructed signals or trades.
        previous_close = int(events[-1]["bar_close_unix"]) if events else None
        missing = (ts - previous_close) // 900 - 1 if previous_close is not None else 0
        if missing < 0:
            raise ValueError("Negative journal gap")
        entry["missed_closed_candles_since_previous"] = missing
        entry["observation_timely_for_same_interval"] = (observed - dt).total_seconds() < 900
        events.append(entry)
        path.parent.mkdir(parents=True, exist_ok=True)
        temp = path.with_suffix(path.suffix + ".tmp")
        try:
            with temp.open("w", encoding="utf-8") as handle:
                json.dump(data, handle, indent=2)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(temp, path)
        finally:
            temp.unlink(missing_ok=True)
    return {"status": "RECORDED", "entry": entry, "total_entries": len(events)}
