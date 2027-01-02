"""Inspect Coinbase BTC US futures public contract snapshot, OFFLINE.

Reported intraday/overnight margin RATES are not independently verified
maintenance margin, liquidation price, or guaranteed account eligibility.
Funding rate is latest FINAL venue rate, NOT forecast for future hours.
"""
from decimal import Decimal
from datetime import datetime

def dec(value):
    d=Decimal(str(value))
    if not d.is_finite():
        raise ValueError("Non-finite contract term")
    return d

def contract_terms(snapshot:dict, *, reference_price:str, contracts:int=1)->dict:
    if snapshot.get("product_id")!="BIP-20DEC30-CDE" or snapshot.get("product_type")!="FUTURE":
        raise ValueError("Unexpected contract ID or type")
    if type(contracts) is not int or contracts<=0:
        raise ValueError("Whole contracts required")
    detail=snapshot.get("future_product_details") or {}
    rate_i=detail.get("intraday_margin_rate") or {}
    rate_o=detail.get("overnight_margin_rate") or {}
    size=dec(detail["contract_size"])
    price=dec(reference_price)
    tick=dec(snapshot["price_increment"])
    if size<=0 or price<=0 or tick<=0 or price%tick:
        raise ValueError("Invalid size, reference price or quote tick")
    if detail.get("contract_root_unit")!="BTC" or detail.get("funding_interval")!="3600s":
        raise ValueError("Unexpected BTC futures underlying or funding interval")
    if detail.get("venue")!="cde":
        raise ValueError("Unexpected futures venue")
    observation=snapshot.get("observed_at_utc")
    if not observation:
        raise ValueError("Missing observation timestamp")
    obs=datetime.fromisoformat(observation.replace("Z","+00:00"))
    if obs.utcoffset() is None or obs.utcoffset().total_seconds()!=0:
        raise ValueError("Invalid observation UTC timestamp")
    funding=dec(detail["funding_rate"])
    notional=size*price*contracts
    requirements={}
    for name,source in (("intraday",rate_i),("overnight",rate_o)):
        requirements[name]={}
        for side in ("long","short"):
            rate=dec(source[f"{side}_margin_rate"])
            if not Decimal(0)<rate<=Decimal(1):
                raise ValueError("Unreasonable reported margin rate")
            requirements[name][side]={
                "reported_rate_fraction":str(rate),
                "estimated_collateral_usd":str(notional*rate)
            }
    return {
        "mode":"COINBASE_PRODUCT_SNAPSHOT_RESEARCH_ONLY",
        "product_id":snapshot["product_id"],
        "observed_at_utc":observation,
        "contract_size_btc":str(size),
        "price_increment_usd":str(tick),
        "reference_price_usd":str(price),
        "contracts":contracts,
        "reference_notional_usd":str(notional),
        "reported_collateral_rate_scenarios":requirements,
        "last_final_hourly_funding_rate":str(funding),
        "last_funding_timestamp":detail.get("funding_time"),
        "one_hour_funding_example_if_rate_repeats_usd":{
            "long_cost":str(notional*funding),
            "short_cost":str(-notional*funding)
        },
        "compatibility_reference_expiry":detail.get("contract_expiry"),
        "warning":"Snapshot, not live rates: Coinbase-reported margin rates do not establish actual maintenance, liquidation, buying power, account approval or next funding payment. Do not infer economic expiry from reference date."
    }
