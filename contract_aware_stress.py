"""Offline BTC CDE contract-aware *scenario comparison*.

Uses SAVED Coinbase-reported intraday/overnight margin rates as simple
reference collateral requirements. Neither is maintenance margin and these
calculations NEVER produce liquidation price, buying power or permission.
The one saved final funding rate is illustrative only, NOT forecast.
"""
from __future__ import annotations

from decimal import Decimal

from venue_terms import contract_terms, dec


def compare_margin_shocks(snapshot: dict, *, side: str, reference_price: str,
                          contracts: int = 1, paper_equity: str = "10000",
                          shock_pcts: tuple[str, ...] = ("0", "5", "10"),
                          funding_hours: int = 1,
                          fee_rate: str = "0.001",
                          slippage_bps: str = "5") -> dict:
    if side not in ("LONG", "SHORT"):
        raise ValueError("Unsupported position side")
    if not type(funding_hours) is int or not 0 <= funding_hours <= 168:
        raise ValueError("Funding study limited to 0-168 assumed hours")
    if not shock_pcts or len(shock_pcts) > 12:
        raise ValueError("Expected 1 to 12 adverse shock values")
    initial = contract_terms(snapshot, reference_price=reference_price, contracts=contracts)
    eq = dec(paper_equity)
    fee, slip = dec(fee_rate), dec(slippage_bps) / Decimal("10000")
    if eq <= 0 or not Decimal(0) <= fee <= Decimal("0.05") or not Decimal(0) <= slip <= Decimal("0.05"):
        raise ValueError("Invalid equity or estimated transaction cost")
    px = dec(reference_price)
    qty = dec(initial["contract_size_btc"]) * contracts
    direction = Decimal(1) if side == "LONG" else Decimal(-1)
    funding_rate = dec(initial["last_final_hourly_funding_rate"])
    rates = initial["reported_collateral_rate_scenarios"]
    rows = []
    for shock_text in shock_pcts:
        shock = dec(shock_text)
        if not Decimal(0) <= shock < Decimal(100):
            raise ValueError("Adverse percentage must be between zero and 100 exclusive")
        shocked = px * (Decimal(1) - direction * shock / Decimal(100))
        if shocked <= 0:
            raise ValueError("Invalid shocked mark")
        entry_fill = px * (Decimal(1) + direction * slip)
        exit_fill = shocked * (Decimal(1) - direction * slip)
        price_pnl = (exit_fill - entry_fill) * qty * direction
        cost = (entry_fill + exit_fill) * qty * fee
        # Fixed snapshot rate repeated over unchanged *entry notional* is an
        # ILLUSTRATION. Real hourly cash postings use venue settlement terms.
        funding_cost = px * qty * funding_rate * funding_hours * direction
        net = price_pnl - cost - funding_cost
        estimated_equity = eq + net
        shocked_notional = shocked * qty
        scenario = {
            "adverse_move_pct": str(shock),
            "shocked_btc_reference_usd": str(shocked),
            "gross_price_and_slippage_pnl_usd": str(price_pnl),
            "estimated_entry_exit_fees_usd": str(cost),
            "hypothetical_funding_cost_usd": str(funding_cost),
            "net_scenario_pnl_usd": str(net),
            "hypothetical_end_equity_usd": str(estimated_equity),
            "reported_margin_rate_collateral_at_shocked_price": {}
        }
        for session in ("intraday", "overnight"):
            rate = dec(rates[session][side.lower()]["reported_rate_fraction"])
            requirement = shocked_notional * rate
            scenario["reported_margin_rate_collateral_at_shocked_price"][session] = {
                "reported_rate": str(rate),
                "illustrative_collateral_usd": str(requirement),
                "arithmetic_equity_minus_collateral_usd": str(estimated_equity - requirement)
            }
        rows.append(scenario)
    return {
        "mode": "OFFLINE_REPORTED_RATE_SHOCK_RESEARCH",
        "product_id": initial["product_id"],
        "snapshot_observed_at_utc": initial["observed_at_utc"],
        "side": side, "contracts": contracts,
        "entry_reference_price_usd": str(px),
        "hypothetical_starting_equity_usd": str(eq),
        "fee_rate_per_side": str(fee),
        "slippage_bps_per_side": str(slip * Decimal("10000")),
        "funding_hours_assumed": funding_hours,
        "last_final_hourly_funding_rate_repeated_for_illustration": str(funding_rate),
        "scenarios": rows,
        "critical_limits": [
            "Product intraday and overnight rates are NOT confirmed account maintenance margin or liquidation thresholds.",
            "Equity minus reported-rate collateral is arithmetic only, never buying power, margin eligibility or liquidation distance.",
            "Funding repeats ONE last-final historical rate hypothetically; actual future hourly rates and cash postings differ.",
            "Shocked reference prices are NOT exchange marks or executable quotes. No venue sessions, liquidation fees, tiering or additional clearing costs.",
            "No Coinbase order submission, strategy approval, trading recommendation or validated edge."
        ]
    }
