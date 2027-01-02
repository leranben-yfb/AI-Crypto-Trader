"""Collect ONLY observed finalized CDE BTC funding rates, never projected rates.

The Advanced Trade FUTURE product response exposes the latest final funding
rate and its associated funding_time. One response does not provide historical
rate series: gaps remain UNKNOWN. This module uses NO Coinbase SDK imports,
accounts, transfers or trade/order operations.
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path

from shadow_journal import exclusive_lock

SCHEMA = 1
PRODUCT = "BIP-20DEC30-CDE"


def utc(value: str) -> datetime:
    date = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    if date.tzinfo is None or date.utcoffset().total_seconds() != 0:
        raise ValueError("Funding timestamps must be UTC")
    return date


def parse_final_funding(product: dict, *, observed_at: datetime | None = None) -> dict:
    """Explicitly preserve final rate's SOURCE timestamp versus observed time."""
    data = product.get("product", product)
    if data.get("product_id") != PRODUCT or data.get("product_type") != "FUTURE":
        raise ValueError("Unexpected futures product")
    details = data.get("future_product_details") or {}
    if details.get("venue") != "cde" or details.get("funding_interval") != "3600s":
        raise ValueError("Unexpected CDE funding interval")
    source_time = utc(details["funding_time"])
    if source_time.minute or source_time.second or source_time.microsecond:
        raise ValueError("Non-hour-aligned final funding source")
    clock = observed_at or datetime.now(timezone.utc)
    if clock.tzinfo is None or clock.utcoffset().total_seconds() != 0:
        raise ValueError("Observation clock must be UTC")
    if source_time > clock:
        raise ValueError("Future final funding timestamp")
    try:
        rate = Decimal(str(details["funding_rate"]))
    except (ValueError, TypeError, InvalidOperation) as error:
        raise ValueError("Invalid final funding rate") from error
    if not rate.is_finite() or abs(rate) > Decimal("0.05"):
        raise ValueError("Invalid final funding rate")
    return {"funding_time_utc": source_time.isoformat(),
            "final_rate_fraction": str(rate),
            "first_observed_utc": clock.isoformat()}


def read_history(path: Path) -> dict:
    path = Path(path)
    if not path.exists():
        return {"schema": SCHEMA, "product_id": PRODUCT, "observations": []}
    result = json.loads(path.read_text(encoding="utf-8"))
    if result.get("schema") != SCHEMA or result.get("product_id") != PRODUCT:
        raise ValueError("Invalid funding journal schema")
    rows = result.get("observations")
    if not isinstance(rows, list):
        raise ValueError("Missing funding observations")
    prev = None
    for index, row in enumerate(rows):
        if not isinstance(row, dict):
            raise ValueError("Invalid funding observation row")
        timestamp = utc(row["funding_time_utc"])
        observed = utc(row["first_observed_utc"])
        if timestamp.minute or timestamp.second or timestamp.microsecond or observed < timestamp:
            raise ValueError("Invalid finalized funding observation timestamp")
        if prev is not None and timestamp <= prev:
            raise ValueError("Funding observations not unique and ordered")
        expected_gap = 0 if prev is None else int((timestamp - prev).total_seconds()) // 3600 - 1
        if row.get("missing_hourly_intervals_since_previous", 0) != expected_gap:
            raise ValueError("Invalid funding observation gap count")
        try:
            rate = Decimal(str(row["final_rate_fraction"]))
        except (ValueError, TypeError, InvalidOperation) as error:
            raise ValueError("Invalid saved final funding rate") from error
        if not rate.is_finite() or abs(rate) > Decimal("0.05"):
            raise ValueError("Invalid saved final funding rate")
        prev = timestamp
    return result


def record_final_funding(path: Path, product: dict, *,
                         observed_at: datetime | None = None) -> dict:
    event = parse_final_funding(product, observed_at=observed_at)
    path = Path(path)
    with exclusive_lock(path):
        data = read_history(path)
        rows = data["observations"]
        source_time = utc(event["funding_time_utc"])
        if rows:
            previous = utc(rows[-1]["funding_time_utc"])
            if source_time < previous:
                raise ValueError("Older final funding record; historical data unavailable")
            if source_time == previous:
                if Decimal(rows[-1]["final_rate_fraction"]) != Decimal(event["final_rate_fraction"]):
                    raise ValueError("Conflicting final rate for same funding timestamp")
                return {"status": "ALREADY_RECORDED", "observation": rows[-1],
                        "total_observations": len(rows), "missing_hourly_intervals_since_previous": 0}
            gap = int((source_time - previous).total_seconds()) // 3600 - 1
            if int((source_time - previous).total_seconds()) % 3600:
                raise ValueError("Misaligned final funding intervals")
        else:
            gap = 0
        event["missing_hourly_intervals_since_previous"] = gap
        rows.append(event)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(path.suffix + ".tmp")
        try:
            with tmp.open("w", encoding="utf-8") as stream:
                json.dump(data, stream, indent=2)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(tmp, path)
        finally:
            tmp.unlink(missing_ok=True)
        return {"status": "RECORDED", "observation": event,
                "total_observations": len(rows), "missing_hourly_intervals_since_previous": gap}


def funding_summary(history: dict) -> dict:
    if history.get("schema") != SCHEMA or history.get("product_id") != PRODUCT:
        raise ValueError("Invalid journal")
    rows = history.get("observations", [])
    missing = 0
    for row in rows:
        missing += int(row.get("missing_hourly_intervals_since_previous", 0))
    return {"mode": "OBSERVED_FINAL_FUNDING_ONLY",
            "observed_final_hours": len(rows),
            "unobserved_hourly_intervals_between_records": missing,
            "last_final_funding_time_utc": rows[-1]["funding_time_utc"] if rows else None,
            "last_final_rate_fraction": rows[-1]["final_rate_fraction"] if rows else None,
            "warning": "Missing hours are UNKNOWN, not interpolated; final rates are not customer cash funding settlements or future-rate forecasts."}
