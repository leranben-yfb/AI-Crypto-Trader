"""Offline provenance of genuine persisted BTC hypothetical paper trades.

Link each actual SQLite INTENT to its matching observed shadow decision,
then follow its ENTRY and EXIT events. No simulated fills are reconstructed.
Unattributable/legacy signals are UNKNOWN, not credited to current model.
No Coinbase API, account mutation, historical backfill or live permission.
"""
from __future__ import annotations

import json
import re
import sqlite3
from collections import Counter
from decimal import Decimal, InvalidOperation
from datetime import datetime, timezone
from pathlib import Path

from forward_paper_audit import _read_only_uri, audit_forward_paper
from research_fingerprint import research_source_fingerprint
from research_signals import MODEL
from shadow_journal import load_journal


def _amount(v) -> Decimal:
    try:
        d=Decimal(str(v))
    except (ValueError, TypeError, InvalidOperation) as exc:
        raise ValueError("Invalid historical paper amount") from exc
    if not d.is_finite():
        raise ValueError("Non-finite paper amount")
    return d


def audit_forward_trade_source_eras(ledger_path: Path, journal_path: Path) -> dict:
    """Attribute simulated completed trades only to confirmed entry signal eras."""
    forward=audit_forward_paper(ledger_path)
    if forward["status"]=="NO_LEDGER":
        return {"mode":"FORWARD_PAPER_SOURCE_ERA_AUDIT_ONLY",
                "trade_authorized":False,"current_source_closed_paper_trades":0,
                "historic_unknown_source_closed_paper_trades":0,
                "total_completed_paper_trades":0,"status":"NO_LEDGER"}
    # Load the shadow journal without reconstructing any missing observations.
    entries=load_journal(journal_path)["entries"]
    by_close={int(x["bar_close_unix"]):x for x in entries}
    if len(by_close)!=len(entries):
        raise ValueError("Duplicate observed signal candle")
    db=sqlite3.connect(_read_only_uri(Path(ledger_path)),uri=True,timeout=5)
    try:
        db.execute("BEGIN")
        rows=db.execute("SELECT kind,bar_start,payload FROM events ORDER BY id").fetchall()
        db.execute("COMMIT")
    finally:
        db.close()

    current_sha=research_source_fingerprint()
    pending=None
    open_trade=None
    closed=Counter()
    net=Counter()
    unknown_reason=Counter()
    for kind, start, raw in rows:
        item=json.loads(raw)
        if kind=="VENUE_CLOSED":
            # Audited by forward_paper_audit; no paper intent, entry or fill.
            continue
        if kind=="INTENT":
            if pending is not None or open_trade is not None:
                raise ValueError("Overlapping hypothetical paper intents")
            signal_close=int(item["signal_close"])
            side=item.get("side")
            if side not in ("LONG","SHORT") or signal_close%900:
                raise ValueError("Malformed paper source intent")
            source=by_close.get(signal_close)
            if source is None:
                era="UNKNOWN"
                unknown_reason["signal_missing_from_shadow_journal"]+=1
            elif source.get("action") != ("WATCH_"+side):
                raise ValueError("Paper intent contradicts shadow decision")
            elif source.get("model") != MODEL:
                era="UNKNOWN"
                unknown_reason["signal_from_other_model"]+=1
            elif source.get("observed_utc") is None:
                era="UNKNOWN"
                unknown_reason["legacy_without_observed_timestamp"]+=1
            else:
                # A SHA256 on a coincident candle must not be attributed to a
                # paper intent unless the original ID and real observation
                # timestamp also match. Never guess a historical linkage.
                when=datetime.fromisoformat(str(source["observed_utc"]).replace("Z","+00:00"))
                if when.tzinfo is None or when.utcoffset()!=timezone.utc.utcoffset(when):
                    raise ValueError("Non-UTC signal provenance timestamp")
                if item.get("id")!=f"{MODEL}:{signal_close}" or int(item.get("observed_ts",-1))!=int(when.timestamp()):
                    era="UNKNOWN"
                    unknown_reason["intent_id_or_observation_time_not_matched"]+=1
                else:
                    signature=source.get("research_source_sha256")
                    if signature is None:
                        era="UNKNOWN"
                        unknown_reason["legacy_without_code_fingerprint"]+=1
                    elif not isinstance(signature,str) or re.fullmatch("[0-9a-f]{64}",signature) is None:
                        raise ValueError("Malformed paper signal source hash")
                    else:
                        era=signature

            pending={"era":era,"side":side,"contracts":int(item["contracts"])}
        elif kind=="SKIPPED":
            if pending is None or open_trade is not None:
                raise ValueError("Unexpected paper skipped intent")
            pending=None
        elif kind=="ENTRY":
            if pending is None or open_trade is not None:
                raise ValueError("Paper entry without open intent")
            if item.get("side") != pending["side"] or int(item["contracts"]) != pending["contracts"]:
                raise ValueError("Paper entry conflicts with observed signal intent")
            open_trade={**pending,"entry_fee":_amount(item["fee"])}
            pending=None
        elif kind=="EXIT":
            if open_trade is None:
                raise ValueError("Paper exit without matching entry")
            if item.get("side") != open_trade["side"] or int(item["contracts"]) != open_trade["contracts"]:
                raise ValueError("Paper exit conflicts with tracked open trade")
            era=open_trade["era"]
            closed[era]+=1
            net[era]+=_amount(item["exit_net_pnl"])-open_trade["entry_fee"]
            open_trade=None
        else:
            raise ValueError("Unexpected persistent paper event")

    if sum(closed.values())!=forward["closed_trades"]:
        raise ValueError("Forward provenance and independent trade audit counts do not reconcile")
    if sum(net.values(),Decimal(0))!=_amount(forward["closed_trade_net_pnl_usd"]):
        raise ValueError("Forward provenance P&L does not reconcile")
    if (open_trade is not None)!=forward["open_paper_position"] or (pending is not None)!=forward["pending_paper_entry"]:
        raise ValueError("Source era open/pending account state disagrees with paper ledger")
    return {
        "mode":"FORWARD_PAPER_SOURCE_ERA_AUDIT_ONLY",
        "trade_authorized":False,
        "status":"NO_COMPLETED_PAPER_TRADES" if not forward["closed_trades"] else "ATTRIBUTED_HYPOTHETICAL_TRADES_NOT_VALIDATED",
        "current_source_sha256":current_sha,
        "current_source_closed_paper_trades":closed[current_sha],
        "current_source_closed_net_pnl_usd":str(net[current_sha]),
        "historic_unknown_source_closed_paper_trades":closed["UNKNOWN"],
        "historic_unknown_source_reasons":dict(unknown_reason),
        "completed_trades_by_source_sha256":{
            k:v for k,v in sorted(closed.items()) if k!="UNKNOWN"
        },
        "total_completed_paper_trades":forward["closed_trades"],
        "total_closed_net_pnl_usd":forward["closed_trade_net_pnl_usd"],
        "warning":"Past paper fills are only assigned when an actual observed source-coded entry can be linked. Missing/legacy entries remain UNKNOWN; no real futures fills or trading authorization."
    }
