"""BTC futures market-data research foundation (strictly read-only).

Coinbase UTC candles are normalized, checked for gaps and aligned to CLOSED bars.
Signals are descriptive measurements, NOT live-trading authorization.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from statistics import mean, stdev
from typing import Any
from venue_calendar import confirms_missing_trading_bars

PRODUCT_ID = "BIP-20DEC30-CDE"
BAR_SECONDS = {"15m": 900, "1h": 3600, "4h": 14400, "1d": 86400}
COINBASE_GRANULARITY = {"15m": "FIFTEEN_MINUTE", "1h": "ONE_HOUR", "4h": "FOUR_HOUR", "1d": "ONE_DAY"}


@dataclass(frozen=True)
class Bar:
    start: int
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    volume: Decimal


def _dict(value: Any) -> dict:
    if isinstance(value, dict):
        return value
    if hasattr(value, "to_dict"):
        return value.to_dict()
    if hasattr(value, "model_dump"):
        return value.model_dump()
    raise TypeError("Unexpected SDK response object")


def _decimal(value: Any) -> Decimal:
    try:
        result = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise ValueError("Invalid numeric candle value") from exc
    if not result.is_finite():
        raise ValueError("Non-finite candle value")
    return result


def normalize_bars(response: Any, seconds: int, *, now: int) -> list[Bar]:
    """Drop incomplete candles, reject invalid OHLCV, and deduplicate by start."""
    obj = _dict(response)
    result: dict[int, Bar] = {}
    for candle in obj.get("candles", []):
        c = _dict(candle)
        try:
            start = int(c["start"])
            bar = Bar(start, *(_decimal(c[key]) for key in ("open", "high", "low", "close", "volume")))
        except (KeyError, ValueError, TypeError) as exc:
            raise ValueError("Invalid Coinbase candle") from exc
        if start % seconds:
            raise ValueError("Candle timestamp not aligned to granularity")
        if min(bar.open, bar.high, bar.low, bar.close) <= 0 or bar.volume < 0:
            raise ValueError("Invalid price/volume in candle")
        if bar.high < max(bar.open, bar.close, bar.low) or bar.low > min(bar.open, bar.close, bar.high):
            raise ValueError("Inconsistent OHLC values")
        if start + seconds > now:
            continue
        previous = result.get(start)
        if previous is not None and previous != bar:
            raise ValueError("Conflicting duplicated candles")
        result[start] = bar
    return [result[key] for key in sorted(result)]


def aggregate_four_hour(hourly: list[Bar]) -> list[Bar]:
    """Assemble complete, UTC-aligned groups of four consecutive hourly bars."""
    groups: dict[int, list[Bar]] = {}
    for bar in hourly:
        start = bar.start - bar.start % BAR_SECONDS["4h"]
        groups.setdefault(start, []).append(bar)
    result = []
    for start, bars in sorted(groups.items()):
        bars = sorted(bars, key=lambda b: b.start)
        if [b.start for b in bars] != [start + k * 3600 for k in range(4)]:
            continue
        result.append(Bar(start, bars[0].open, max(b.high for b in bars),
                          min(b.low for b in bars), bars[-1].close,
                          sum((b.volume for b in bars), Decimal("0"))))
    return result


def missing_intervals(bars: list[Bar], seconds: int, *, limit: int = 12) -> list[dict]:
    """Describe missing UTC periods without inventing or interpolating candles."""
    missing = []
    for previous, following in zip(bars, bars[1:]):
        start = previous.start + seconds
        if start >= following.start:
            continue
        count = (following.start - start) // seconds
        missing.append({
            "first_missing_start_utc": datetime.fromtimestamp(start, tz=timezone.utc).isoformat(),
            "missing_count": count,
            "next_observed_start_utc": datetime.fromtimestamp(following.start, tz=timezone.utc).isoformat()
        })
        if len(missing) >= limit:
            break
    return missing


def latest_contiguous_bars(bars: list[Bar], seconds: int, *,
                           allow_verified_closure: bool = False) -> list[Bar]:
    """A technical series must never bridge a gap as if it were one candle."""
    if not bars:
        return []
    start = len(bars) - 1
    while start > 0:
        before, after = bars[start-1], bars[start]
        if after.start - before.start == seconds:
            start -= 1
        elif (allow_verified_closure and confirms_missing_trading_bars(
                before.start, after.start, seconds)):
            # Skip no actual candle. Real OHLC either side can contribute
            # to indicators, but only across an officially closed session.
            start -= 1
        else:
            break
    return bars[start:]


def quality(bars: list[Bar], seconds: int, *, now: int,
            min_count: int = 50, allow_verified_closure: bool = False) -> dict:
    if not bars:
        return {"ok": False, "reason": "no_closed_bars", "count": 0}
    gaps = sum(max(0, (b.start - a.start) // seconds - 1) for a, b in zip(bars, bars[1:]))
    continuous = latest_contiguous_bars(
        bars, seconds, allow_verified_closure=allow_verified_closure)
    age = now - (bars[-1].start + seconds)
    max_delay = seconds * 2
    enough = len(continuous) >= min_count
    recent = 0 <= age <= max_delay
    ok = enough and recent
    reason = ("insufficient_contiguous_history" if not enough else "stale_data" if not recent
              else "recent_contiguous_history_ok_historical_gaps" if gaps else "ok")
    return {"ok": ok, "count": len(bars), "missing_bars": gaps,
            "missing_intervals_utc": missing_intervals(bars, seconds),
            "latest_contiguous_count": len(continuous),
            "seconds_since_last_close": age,
            "last_close_utc": datetime.fromtimestamp(bars[-1].start + seconds, tz=timezone.utc).isoformat(),
            "reason": reason, "history_has_gaps": bool(gaps)}


def metrics(bars: list[Bar]) -> dict:
    if len(bars) < 51:
        return {"status": "INSUFFICIENT_HISTORY"}
    closes = [float(b.close) for b in bars]
    high = [float(b.high) for b in bars]
    low = [float(b.low) for b in bars]
    returns = [closes[k] / closes[k-1] - 1 for k in range(1, len(closes))]
    tr = [max(high[k] - low[k], abs(high[k] - closes[k-1]), abs(low[k] - closes[k-1]))
          for k in range(1, len(bars))]
    sma20 = mean(closes[-20:])
    sma50 = mean(closes[-50:])
    vol20 = stdev(returns[-20:]) if len(returns) >= 20 else None
    atr14 = mean(tr[-14:])
    trend = "BULL" if closes[-1] > sma20 > sma50 else "BEAR" if closes[-1] < sma20 < sma50 else "MIXED"
    return {"status": "OK", "close": closes[-1], "sma20": round(sma20, 5),
            "sma50": round(sma50, 5), "momentum20_pct": round((closes[-1] / closes[-21] - 1) * 100, 4),
            "realized_bar_vol20_pct": round(vol20 * 100, 4),
            "atr14": round(atr14, 5), "trend": trend}


def fetch_candles(client: Any, product_id: str, timeframe: str, *, now: int, count: int = 200) -> list[Bar]:
    seconds = BAR_SECONDS[timeframe]
    if not 60 <= count <= 280:
        raise ValueError("Supported history count is 60 through 280")
    end = now - now % seconds
    start = end - count * seconds
    response = client.get_candles(product_id=product_id, start=str(start), end=str(end),
                                  granularity=COINBASE_GRANULARITY[timeframe], limit=count)
    return normalize_bars(response, seconds, now=now)


def market_snapshot(client: Any, *, product_id: str = PRODUCT_ID, now: int | None = None) -> dict:
    now = int(datetime.now(timezone.utc).timestamp()) if now is None else int(now)
    snapshots = {}
    for tf in ("15m", "1h", "4h", "1d"):
        bars = fetch_candles(client, product_id, tf, now=now, count=260 if tf == "1h" else 200)
        snapshots[tf] = {"quality": quality(
            bars, BAR_SECONDS[tf], now=now, allow_verified_closure=True),
                         "metrics": metrics(latest_contiguous_bars(
                             bars, BAR_SECONDS[tf], allow_verified_closure=True))}
    all_ok = all(v["quality"]["ok"] and v["metrics"]["status"] == "OK"
                 for v in snapshots.values())
    return {"mode": "READ_ONLY_RESEARCH", "product_id": product_id,
            "as_of_utc": datetime.fromtimestamp(now, tz=timezone.utc).isoformat(),
            "data_usable_for_research": all_ok, "timeframes": snapshots,
            "warning": "Measurements only; no validated trading edge, order generation, or live authority."}
