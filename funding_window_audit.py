"""Offline funding coverage audit: no missing-hour interpolation.

Research-only reconstruction. Not an account statement, not an exchange cash
settlement, and never allowed to modify simulated ledger or authorize orders.
Use finalized rates only for RETROSPECTIVE analysis once actually observed.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation

from final_funding_journal import PRODUCT, SCHEMA, utc


def funding_window_audit(history: dict, *, start_utc: str, end_utc: str,
                         contracts: int = 1, reference_btc_usd: str = "50000",
                         side: str = "LONG", contract_btc: str = "0.01") -> dict:
    """Require observed final rates for ALL hour boundaries in (start, end].

    This arbitrary interval convention is a research attribution window. It
    is not a validated Coinbase cash-posting or funding-liability schedule.
    """
    if not isinstance(history, dict) or history.get("schema") != SCHEMA or history.get("product_id") != PRODUCT:
        raise ValueError("Unexpected funding source")
    if side not in ("LONG", "SHORT") or type(contracts) is not int or contracts < 1:
        raise ValueError("Invalid research side or contract count")
    start, end = utc(start_utc), utc(end_utc)
    for stamp in (start, end):
        if stamp.minute or stamp.second or stamp.microsecond:
            raise ValueError("Funding window must align to full hours")
    hours = (end - start).total_seconds() / 3600
    if hours < 1 or hours > 168 or not hours.is_integer():
        raise ValueError("Funding audit supports 1-168 hours")
    try:
        price = Decimal(str(reference_btc_usd))
        unit = Decimal(str(contract_btc))
    except (ValueError, TypeError, InvalidOperation) as err:
        raise ValueError("Invalid price or contract size") from err
    if not price.is_finite() or price <= 0 or not unit.is_finite() or unit <= 0:
        raise ValueError("Invalid price or contract size")
    samples = {}
    for item in history.get("observations", []):
        stamp = utc(item["funding_time_utc"])
        observed = utc(item["first_observed_utc"])
        if observed < stamp or stamp.minute or stamp.second or stamp.microsecond:
            raise ValueError("Invalid funding observation timestamps")
        try:
            rate = Decimal(str(item["final_rate_fraction"]))
        except (ValueError, TypeError, InvalidOperation) as err:
            raise ValueError("Invalid final rate") from err
        if not rate.is_finite() or abs(rate) > Decimal("0.05"):
            raise ValueError("Invalid final rate")
        if stamp in samples:
            raise ValueError("Duplicate finalized funding hour")
        samples[stamp] = rate
    required = [start + timedelta(hours=i) for i in range(1, int(hours) + 1)]
    missing = [stamp for stamp in required if stamp not in samples]
    # A complete window can use final rates retrospectively, NOT for decisions
    # at the beginning of the window or as a future funding forecast.
    total_rate = sum((samples[stamp] for stamp in required if stamp in samples), Decimal(0))
    signed_cost = None
    if not missing:
        direction = Decimal(1) if side == "LONG" else Decimal(-1)
        signed_cost = str(price * unit * contracts * total_rate * direction)
    return {
        "mode": "OFFLINE_RETROSPECTIVE_FUNDING_COVERAGE",
        "product_id": PRODUCT, "side": side, "contracts": contracts,
        "reference_btc_usd": str(price), "contract_btc": str(unit),
        "window_start_exclusive_utc": start.isoformat(),
        "window_end_inclusive_utc": end.isoformat(),
        "required_hourly_rates": len(required),
        "observed_required_hours": len(required) - len(missing),
        "missing_required_hours_utc": [d.isoformat() for d in missing],
        "coverage_complete": not missing,
        "retrospective_signed_funding_cost_usd": signed_cost,
        "status": "COMPLETE_RESEARCH_WINDOW" if not missing else "INCOMPLETE_UNKNOWN_FUNDING",
        "warning": "Uses final observed rates and fixed reference notional for retrospective study only. Missing hours produce NO cost estimate; actual Coinbase cash settlements and variable notional may differ. Never an order signal."
    }
