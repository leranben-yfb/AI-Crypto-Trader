"""Fail-closed interpretation of read-only Coinbase US CFM futures account data.

This function NEVER authorizes trades. It cannot estimate liquidation prices,
exchange-maintenance rules or actual account trading eligibility.

Only call with an authenticated read-only futures_balance_summary object.
Do not commit PRIVATE account snapshots to public repositories.
"""
from __future__ import annotations
from decimal import Decimal, InvalidOperation

RISKY_LEVELS = {
    "MARGIN_LEVEL_TYPE_WARNING",
    "MARGIN_LEVEL_TYPE_DANGER",
    "MARGIN_LEVEL_TYPE_LIQUIDATION"
}
EXPECTED_LEVELS = RISKY_LEVELS | {
    "MARGIN_LEVEL_TYPE_BASE", "MARGIN_LEVEL_TYPE_UNSPECIFIED"
}
EXPECTED_WINDOWS = {
    "intraday": "FCM_MARGIN_WINDOW_TYPE_INTRADAY",
    "overnight": "FCM_MARGIN_WINDOW_TYPE_OVERNIGHT"
}


def _money(data, field, reasons):
    value = data.get(field)
    if not isinstance(value, dict) or value.get("currency") != "USD":
        reasons.append(f"{field}: missing USD amount")
        return None
    try:
        amount = Decimal(str(value["value"]))
    except (KeyError, TypeError, ValueError, InvalidOperation):
        reasons.append(f"{field}: invalid amount")
        return None
    if not amount.is_finite() or amount < 0:
        reasons.append(f"{field}: non-finite or negative amount")
        return None
    return amount


def assess_futures_account(summary: dict | None, *, minimum_reference_collateral: str = "50") -> dict:
    """A strict *research data-quality screen*, never a live trading risk gate.

    Even all fields present and healthy cannot approve live orders; brokerage
    permissions, product quotes, venue maintenance, session and other checks
    must be conducted separately before any actual execution system.
    """
    reasons = []
    if not isinstance(summary, dict):
        return {"mode": "READ_ONLY_ACCOUNT_RISK_RESEARCH",
                "status": "UNAVAILABLE", "trade_authorized": False,
                "reasons": ["Futures account summary unavailable"], "metrics": {}}
    try:
        required = Decimal(str(minimum_reference_collateral))
    except (ValueError, TypeError, InvalidOperation) as error:
        raise ValueError("Invalid illustrative minimum") from error
    if not required.is_finite() or required <= 0:
        raise ValueError("Invalid illustrative minimum")

    buying_power = _money(summary, "futures_buying_power", reasons)
    available = _money(summary, "available_margin", reasons)
    initial = _money(summary, "initial_margin", reasons)
    buffer = _money(summary, "liquidation_buffer_amount", reasons)
    windows = {}
    for name, expected_type in EXPECTED_WINDOWS.items():
        details = summary.get(f"{name}_margin_window_measure")
        if not isinstance(details, dict) or not details:
            reasons.append(f"{name} margin window details unavailable")
            windows[name] = "UNKNOWN"
            continue
        level = details.get("margin_level")
        if level not in EXPECTED_LEVELS:
            reasons.append(f"{name} margin level unknown")
            windows[name] = "UNKNOWN"
        elif level in RISKY_LEVELS:
            reasons.append(f"{name} margin level reports {level}")
            windows[name] = "RISK"
        elif level == "MARGIN_LEVEL_TYPE_UNSPECIFIED":
            reasons.append(f"{name} margin level unspecified")
            windows[name] = "UNKNOWN"
        else:
            if details.get("margin_window_type") != expected_type:
                reasons.append(f"{name} margin window type mismatch")
                windows[name] = "UNKNOWN"
            elif not all(key in details for key in ("maintenance_margin", "initial_margin", "liquidation_buffer")):
                reasons.append(f"{name} margin requirements incomplete")
                windows[name] = "UNKNOWN"
            else:
                windows[name] = "REPORTED_BASE_LEVEL"
    # Never infer safety from the percentage alone. Zero/near-zero collateral
    # combined with a huge percentage is NOT enough to fund a contract.
    if available is not None and available < required:
        reasons.append("Available margin below illustrative collateral threshold")
    if buying_power is not None and buying_power < required:
        reasons.append("Futures buying power below illustrative collateral threshold")
    if buffer is not None and buffer <= Decimal("0.01"):
        reasons.append("Liquidation buffer amount near zero; percentage ignored")
    if any(v == "RISK" for v in windows.values()):
        status = "RISK_WARNING"
    elif available is None or buying_power is None or available < required or buying_power < required:
        status = "BLOCKED_INSUFFICIENT_OR_UNKNOWN"
    elif reasons:
        status = "UNVERIFIED"
    else:
        status = "REFERENCE_FIELDS_PRESENT_NOT_AUTHORIZED"
    return {
        "mode": "READ_ONLY_ACCOUNT_RISK_RESEARCH",
        "status": status, "trade_authorized": False,
        "illustrative_minimum_usd": str(required),
        "window_states": windows,
        "metrics": {
            "available_margin_usd": str(available) if available is not None else None,
            "futures_buying_power_usd": str(buying_power) if buying_power is not None else None,
            "initial_margin_usd": str(initial) if initial is not None else None,
            "liquidation_buffer_amount_usd": str(buffer) if buffer is not None else None
        },
        "reasons": reasons,
        "notice": "Account-level research diagnostic only; missing/positive fields never authorize trading or establish liquidation safety."
    }
