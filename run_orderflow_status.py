"""Read-only offline inspection of last sanitized live FUTURES stream report."""
from __future__ import annotations
import argparse
import json
from datetime import datetime,timezone
from pathlib import Path

from crypto_market import PRODUCT_ID
from run_live_futures_flow import DEFAULT_STATUS
from live_flow_sample_archive import inspect_sample_archive


def inspect_stream_status(path: Path=DEFAULT_STATUS,*,now: datetime | None=None,
                          stale_after_seconds: int=20) -> dict:
    if type(stale_after_seconds) is not int or not 1<=stale_after_seconds<=3600:
        raise ValueError("Invalid status freshness horizon")
    if now is None:
        now=datetime.now(timezone.utc)
    if now.tzinfo is None or now.utcoffset().total_seconds()!=0:
        raise ValueError("UTC required")
    path=Path(path)
    archive=inspect_sample_archive(path.with_name("futures_flow_samples.sqlite"))
    if not path.exists():
        return {"mode":"LIVE_FUTURES_FLOW_STATUS_INSPECTION_ONLY",
                "status":"NOT_STARTED","trade_authorized":False,
                "historical_public_flow_samples":archive["samples"],
                "contract_product":PRODUCT_ID,
                "notice":"No local public BTC futures stream report exists."}
    obj=json.loads(path.read_text(encoding="utf-8"))
    if (obj.get("mode")!="LIVE_FUTURES_ORDER_FLOW_RESEARCH_ONLY"
            or obj.get("trade_authorized") is not False
            or obj.get("market_data_product_id")!=PRODUCT_ID):
        raise ValueError("Unrecognized public futures risk report")
    stamp=datetime.fromisoformat(obj["updated_at_utc"].replace("Z","+00:00"))
    if stamp.tzinfo is None or stamp.utcoffset().total_seconds()!=0:
        raise ValueError("Invalid UTC source timestamp")
    age=(now-stamp).total_seconds()
    if age< -5:
        raise ValueError("Future risk report timestamp")
    verified=(age<=stale_after_seconds and
              obj.get("depth_status")=="BOOK_VERIFIED_RESEARCH_ONLY"
              and obj.get("contract_book_confirmed_this_connection") is True
              and obj.get("stream_state")=="VERIFIED_FUTURES_BOOK_STREAM")
    return {"mode":"LIVE_FUTURES_FLOW_STATUS_INSPECTION_ONLY",
            "trade_authorized":False,"contract_product":PRODUCT_ID,
            "status":"FRESH_VERIFIED_FUTURES_BOOK_RESEARCH_ONLY" if verified else
                     "UNVERIFIED_OR_STALE_LIVE_FUTURES_FEED",
            "age_seconds":int(age),
            "stream_state":obj.get("stream_state"),
            "depth_status":obj.get("depth_status"),
            "connection_attempts":obj.get("session_connection_attempts"),
            "historical_public_flow_samples":archive["samples"],
            "verified_book_sample_observations":archive.get("verified_stream_samples",0),
            "public_websocket_envelopes":obj.get("processed_public_ws_envelopes"),
            "best_bid":obj.get("best_bid") if verified else None,
            "best_ask":obj.get("best_ask") if verified else None,
            "spread_bps":obj.get("spread_bps") if verified else None,
            "resting_book_imbalance":obj.get("top_n_book_quantity_imbalance") if verified else None,
            "executed_trade_imbalance":obj.get("executed_flow_imbalance_unverified_units") if verified else None,
            "live_paper_risk_flags":(
                (obj.get("open_paper_position_flow_risk") or {}).get("risk_flags")
                if verified else ["UNVERIFIED_OR_STALE_FUTURES_FEED"]),
            "original_fixed_paper_flow_risk_flags":(
                (obj.get("original_fixed_paper_flow_risk") or {}).get("risk_flags")
                if verified else ["UNVERIFIED_OR_STALE_FUTURES_FEED"]),
            "last_sanitized_failure":obj.get("last_sanitized_failure"),
            "last_error_code":obj.get("last_error_code"),
            "important":"Public market-depth/flow data do NOT adjust the simulated protective stop or authorize real Coinbase orders."}


def main():
    p=argparse.ArgumentParser(description="Offline status of public BTC futures order-flow stream")
    p.add_argument("--status-path",type=Path,default=DEFAULT_STATUS)
    p.add_argument("--json",action="store_true")
    args=p.parse_args()
    r=inspect_stream_status(args.status_path)
    if args.json:
        print(json.dumps(r,indent=2))
    else:
        print("ELMS BTC FUTURES LIVE ORDER-BOOK RESEARCH (READ ONLY)")
        print("="*55)
        print("Status:",r["status"])
        print("Product:",r["contract_product"])
        for key,label in (("stream_state","WebSocket"),
                          ("age_seconds","Last local report age in seconds"),
                          ("historical_public_flow_samples","Saved actual public flow samples"),
                          ("verified_book_sample_observations","Verified futures depth samples"),
                          ("best_bid","Verified bid"),("best_ask","Verified ask"),
                          ("spread_bps","Verified spread bps"),
                          ("resting_book_imbalance","Resting quantity imbalance"),
                          ("executed_trade_imbalance","Trade aggressor imbalance"),
                          ("live_paper_risk_flags","Adaptive paper position risk alerts"),
                          ("original_fixed_paper_flow_risk_flags","Original fixed paper risk alerts"),
                          ("last_error_code","Sanitized error code"),
                          ("last_sanitized_failure","Failure stage/channel/sequence")):
            if key in r:
                print(label+":",r[key])
        print("NO EXCHANGE ORDERS OR AUTOMATIC STREAM-DRIVEN STOP CHANGES.")
    return 0


if __name__=="__main__":
    raise SystemExit(main())
