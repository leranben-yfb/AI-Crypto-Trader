"""Sanitized local BTC research failure stage diagnostics (NO credential values).

Use fixed error codes instead of raw SDK exception strings. Local status file
contains only stage, UTC time, exception type and scan number.
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path

STAGES={"startup","paper_market_sync","final_funding_observation",
        "market_archive_checkpoint","adaptive_paper_sync","status_heartbeat"}
KNOWN={
    "Refusing to journal a trading candidate with stale or incomplete market data":
        "MARKET_DATA_QUALITY_GATE",
    "Paper candle catch-up gap; cannot resume safely":
        "UNEXPECTED_PAPER_CANDLE_GAP",
    "Historical 15-minute candle gap; paper state unchanged":
        "UNEXPECTED_PAPER_CANDLE_GAP",
    "Exposure exists across venue maintenance; manual paper review required":
        "OPEN_EXPOSURE_DURING_VENUE_CLOSURE",
    "Conflicting overlapping market candle":
        "ARCHIVE_CANDLE_CONFLICT",
    "Missing or out-of-order paper candle":
        "PAPER_CANDLE_SEQUENCE_GAP"
}


def failure_code(error: Exception) -> str:
    # Only match exact messages that our code defines, not raw exceptions
    # that may include private REST URLs, credentials or account data.
    return KNOWN.get(str(error), "UNCLASSIFIED_"+type(error).__name__.upper()[:32])


def record_monitor_failure(heartbeat_path: Path, *, stage: str,
                           error: Exception, cycle: int) -> Path:
    if stage not in STAGES or type(cycle) is not int or cycle < 0:
        raise ValueError("Invalid monitoring error-report metadata")
    path=Path(heartbeat_path).with_name("research_last_failure.json")
    path.parent.mkdir(parents=True,exist_ok=True)
    report={
        "mode":"ELMS_LOCAL_REDACTED_RESEARCH_FAILURE",
        "trade_authorized":False,
        "recorded_at_utc":datetime.now(timezone.utc).isoformat(),
        "failed_stage":stage,
        "error_type":type(error).__name__,
        "error_code":failure_code(error),
        "last_completed_scan_count":cycle,
        "warning":"Failure code is sanitized; no raw SDK message, account, credential or exchange order. No actual trade was submitted."
    }
    temp=path.with_suffix(".json.tmp")
    try:
        with temp.open("w",encoding="utf-8") as out:
            json.dump(report,out,indent=2)
            out.flush()
            os.fsync(out.fileno())
        os.replace(temp,path)
    finally:
        temp.unlink(missing_ok=True)
    return path
