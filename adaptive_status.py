"""Inspection of isolated forward adaptive BTC paper state; no writes or keys."""
from __future__ import annotations
import json
import sqlite3
from pathlib import Path
from urllib.parse import quote
from adaptive_forward_paper import _read


def inspect_adaptive(ledger_path: Path=Path("runtime/adaptive_paper_v1.sqlite")) -> dict:
    path=Path(ledger_path)
    base={"mode":"ADAPTIVE_BTC_RESEARCH_STATUS_ONLY","trade_authorized":False}
    if not path.is_file():
        return {**base,"status":"NOT_ACTIVATED",
                "notice":"Adaptive forward paper cycle has not been launched."}
    uri="file:"+quote(str(path.resolve()).replace("\\","/"),safe="/:")+"?mode=ro"
    db=sqlite3.connect(uri,uri=True,timeout=5)
    try:
        db.execute("BEGIN")
        row=db.execute("SELECT state FROM adaptive_account WHERE id=1").fetchone()
        if row is None:
            raise ValueError("Adaptive paper account missing")
        data,sim=_read(row[0])
        rows=db.execute("SELECT kind,payload FROM adaptive_events ORDER BY id").fetchall()
        db.execute("COMMIT")
    finally:
        db.close()
    events=[(kind,json.loads(payload)) for kind,payload in rows]
    allowed={"ACTIVATED","INTENT","ENTRY","SKIPPED","EXIT",
             "STOP_PROPOSED","STOP_EFFECTIVE","RISK_OBSERVED",
             "POLICY_IMPLEMENTATION_PATCH"}
    if any(kind not in allowed for kind,_ in events):
        raise ValueError("Unknown adaptive audit event")
    if not events or events[0][0]!="ACTIVATED":
        raise ValueError("Missing immutable adaptive activation event")
    if len([1 for k,_ in events if k=="EXIT"])!=len(sim.trades):
        raise ValueError("Adaptive closed trade journal disagrees")
    if [p for k,p in events if k=="EXIT"]!=sim.trades:
        raise ValueError("Adaptive exit history differs")
    last_risk=next((p for k,p in reversed(events) if k=="RISK_OBSERVED"),None)
    kind=data["policy"]
    return {**base,"status":("FORWARD_ADAPTIVE_RESEARCH_ACTIVE" if
                            kind=="BTC_ADAPTIVE_15M_SHADOW_V1" else
                            "FORWARD_FIXED_CONTROL_ACTIVE"),
            "research_policy":kind,
            "activated_after_candle_start_unix":data["activated_after_bar_start"],
            "policy_source_sha256":data["policy_source_sha256"],
            "known_implementation_patches":sum(k=="POLICY_IMPLEMENTATION_PATCH" for k,_ in events),
            "last_processed_candle_start_unix":sim.last_bar_start,
            "closed_simulated_trades":len(sim.trades),
            "open_simulated_position":sim.position is not None,
            "pending_simulated_entry":sim.pending is not None,
            "pending_protective_changes":len(data["queued_stops"]),
            "side":sim.position.side if sim.position else None,
            "contracts":sim.position.contracts if sim.position else 0,
            "entry_simulated_price":str(sim.position.entry_price) if sim.position else None,
            "initial_stop":data["active_shadow"]["original_stop"] if sim.position else None,
            "effective_stop":str(sim.position.stop) if sim.position else None,
            "future_proposed_stop":data["queued_stops"][-1]["stop"] if data["queued_stops"] else None,
            "target":str(sim.position.target) if sim.position else None,
            "paper_cash_usd":str(sim.cash),
            "hypothetical_equity_usd":str(sim.equity()),
            "realized_pnl_usd":str(sim.cash-sim.starting_equity),
            "last_dynamic_risk_observation":last_risk,
            "lifecycle_event_counts":{k:sum(x==k for x,_ in events) for k in sorted(allowed)},
            "caveat":"15m OHLC next-future-bar simulated stop changes only. Neither real-time order book nor live order/stop."}
