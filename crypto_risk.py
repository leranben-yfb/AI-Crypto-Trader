"""Research-only deterministic whole-contract sizing; never an order instruction."""
from decimal import Decimal, ROUND_DOWN


def size_contracts(*, equity: str, entry: str, stop: str, contract_btc: str = "0.01",
                   max_loss_fraction: str = "0.0025", max_notional_fraction: str = "0.10",
                   max_leverage: str = "1") -> dict:
    """Calculate conservative maximum contracts using *price stop distance*.

    Does not account for gaps, funding, maker/taker fees, or venue margin changes.
    A usable execution risk engine would need independent additional caps.
    """
    values = [Decimal(str(x)) for x in (equity, entry, stop, contract_btc,
                                         max_loss_fraction, max_notional_fraction, max_leverage)]
    eq, px, st, unit, loss, exposure, leverage = values
    if not all(x.is_finite() for x in values):
        raise ValueError("Non-finite input")
    if eq <= 0 or px <= 0 or st <= 0 or unit <= 0 or leverage < 1:
        raise ValueError("Invalid equity, price, contract or leverage")
    if px == st or not Decimal("0") < loss <= Decimal("0.01") or not Decimal("0") < exposure <= 1:
        raise ValueError("Invalid stop distance or limits")
    risk_unit = abs(px - st) * unit
    notional_unit = px * unit
    by_stop = (eq * loss / risk_unit).to_integral_value(rounding=ROUND_DOWN)
    by_exposure = (eq * exposure / notional_unit).to_integral_value(rounding=ROUND_DOWN)
    # Notional cap is independent of leverage; leverage can't create extra risk budget.
    by_leverage = (eq * leverage / notional_unit).to_integral_value(rounding=ROUND_DOWN)
    count = int(min(by_stop, by_exposure, by_leverage))
    return {"status": "RESEARCH_ONLY", "contracts": count,
            "risk_per_contract_usd": str(risk_unit), "notional_per_contract_usd": str(notional_unit),
            "estimated_stop_risk_usd": str(risk_unit * count),
            "estimated_notional_usd": str(notional_unit * count),
            "can_size": count >= 1,
            "note": "Estimated stop risk excludes fees, gaps, funding, and slippage. Not a trade authorization."}
