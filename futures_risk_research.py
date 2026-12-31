"""Hypothetical futures shock, fee, funding and margin-buffer research.

NO order APIs, Coinbase SDK, broker balances, official venue margin models,
or claim of a liquidation price. All rates are explicitly user assumptions.
Funding sign convention: positive rate => LONG pays / SHORT receives.
"""
from __future__ import annotations
from decimal import Decimal

def D(x):
    try:
        result=Decimal(str(x))
    except Exception as error:
        raise ValueError("Invalid numerical assumption") from error
    if not result.is_finite():
        raise ValueError("Non-finite numerical assumption")
    return result


def stress_position(*, side: str, contracts: int, entry_price: str,
                    initial_paper_equity: str, adverse_move_pct: str,
                    hours_held: int, hourly_funding_rate: str,
                    maintenance_fraction: str,
                    fee_rate_per_side: str = "0.001",
                    slippage_bps_per_side: str = "5",
                    contract_btc: str = "0.01") -> dict:
    """Compute a shocked hypothetical equity and margin buffer, not liquidation."""
    if side not in ("LONG","SHORT"):
        raise ValueError("Side must be LONG or SHORT")
    if type(contracts) is not int or contracts <= 0:
        raise ValueError("Whole positive contract count required")
    if type(hours_held) is not int or not 0 <= hours_held <= 24*365:
        raise ValueError("Invalid holding hours")
    px,eq,move,fr,mr,fee,bps,unit=map(D,(
        entry_price,initial_paper_equity,adverse_move_pct,hourly_funding_rate,
        maintenance_fraction,fee_rate_per_side,slippage_bps_per_side,contract_btc))
    if px<=0 or eq<=0 or unit<=0 or not 0<=move<100:
        raise ValueError("Invalid price, equity, contract size or adverse shock")
    if not 0<=mr<1 or not 0<=fee<=D("0.05") or not 0<=bps<=500:
        raise ValueError("Invalid maintenance or transaction cost assumptions")
    if not -D("0.01")<=fr<=D("0.01"):
        raise ValueError("Hourly funding outside research bounds")
    quantity=unit*contracts
    direction=D(1) if side=="LONG" else D(-1)
    shocked_px=px*(D(1)-direction*move/D(100))
    if shocked_px<=0:
        raise ValueError("Invalid shocked contract price")
    slip=bps/D(10000)
    # Adverse entry/exit slippage; the shock is expressed from reference entry.
    entry_fill=px*(D(1)+direction*slip)
    exit_fill=shocked_px*(D(1)-direction*slip)
    pnl=(exit_fill-entry_fill)*quantity*direction
    entry_fee=entry_fill*quantity*fee
    exit_fee=exit_fill*quantity*fee
    # Simplified constant signed funding over entry notional; real floating
    # hourly settlement depends on mark/index and actual exchange conventions.
    funding_cost=px*quantity*fr*hours_held*direction
    net=pnl-entry_fee-exit_fee-funding_cost
    stressed_equity=eq+net
    # Illustrative maintenance requirement against shocked mark notional.
    maintenance_requirement=shocked_px*quantity*mr
    margin_buffer=stressed_equity-maintenance_requirement
    return {
        "mode":"HYPOTHETICAL_FUTURES_STRESS_ONLY",
        "side":side, "contracts":contracts,
        "adverse_move_pct":str(move), "hours_held":hours_held,
        "entry_reference_usd":str(px), "shocked_reference_usd":str(shocked_px),
        "assumptions":{
            "contract_btc":str(unit), "hourly_funding_rate":str(fr),
            "maintenance_fraction":str(mr),
            "fee_rate_per_side":str(fee),
            "slippage_bps_per_side":str(bps)
        },
        "gross_price_and_slippage_pnl_usd":str(pnl),
        "entry_fee_usd":str(entry_fee), "exit_fee_usd":str(exit_fee),
        "signed_funding_cost_usd":str(funding_cost),
        "net_hypothetical_pnl_usd":str(net),
        "stressed_paper_equity_usd":str(stressed_equity),
        "illustrative_maintenance_requirement_usd":str(maintenance_requirement),
        "illustrative_margin_buffer_usd":str(margin_buffer),
        "below_assumed_maintenance":margin_buffer<0,
        "warning":"Not a Coinbase margin model or liquidation prediction. Funding, mark price, liquidation fees, session rules, tiered margin and exchange changes not validated."
    }
