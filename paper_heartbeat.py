"""Local monitor heartbeat: signed-off state, NOT independent process proof.

A recent heartbeat means a monitoring cycle completed recently. It cannot
prove a process is alive between cycles. Mark STOPPED on clean termination;
a crash leaves a stale RUNNING marker for operators to investigate.
"""
from __future__ import annotations
import json
import os
from datetime import datetime, timezone
from pathlib import Path

SCHEMA=1

def write_heartbeat(path: Path, *, state: str, cycles: int, at: datetime | None=None):
    if state not in ("RUNNING", "STOPPED", "HALTED") or not isinstance(cycles,int) or cycles<0:
        raise ValueError("Invalid heartbeat state")
    now=at or datetime.now(timezone.utc)
    if now.tzinfo is None or now.utcoffset().total_seconds()!=0:
        raise ValueError("Heartbeat requires UTC timestamp")
    path=Path(path)
    path.parent.mkdir(parents=True,exist_ok=True)
    record={"schema":SCHEMA,"state":state,"successful_cycles":cycles,
            "last_update_utc":now.isoformat()}
    temp=path.with_suffix(path.suffix+".tmp")
    try:
        with temp.open("w",encoding="utf-8") as stream:
            json.dump(record,stream,indent=2)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp,path)
    finally:
        temp.unlink(missing_ok=True)
    return record

def inspect_heartbeat(path: Path, *, now: datetime | None=None,
                      stale_seconds: int=720) -> dict:
    if not isinstance(stale_seconds,int) or stale_seconds<1:
        raise ValueError("Invalid heartbeat freshness threshold")
    path=Path(path)
    if not path.exists():
        return {"status":"NOT_RECORDED","last_state":None,"age_seconds":None,
                "notice":"No process uptime can be inferred."}
    record=json.loads(path.read_text(encoding="utf-8"))
    if record.get("schema")!=SCHEMA or record.get("state") not in ("RUNNING","STOPPED","HALTED"):
        raise ValueError("Invalid heartbeat schema")
    stamp=datetime.fromisoformat(record["last_update_utc"])
    if stamp.tzinfo is None or stamp.utcoffset().total_seconds()!=0:
        raise ValueError("Invalid heartbeat UTC timestamp")
    clock=now or datetime.now(timezone.utc)
    if clock.tzinfo is None or clock.utcoffset().total_seconds()!=0:
        raise ValueError("UTC time required")
    age=(clock-stamp).total_seconds()
    if age < -5:
        raise ValueError("Heartbeat timestamp is in the future")
    # Combined read-only BTC monitor evaluates every 300s; 180s would
    # incorrectly report STALE_HEARTBEAT between perfectly normal scans.
    # Default to 720s (two missed nominal scan periods plus jitter).
    # Status is a data freshness observation, never independent uptime proof.
    status=("STOPPED" if record["state"]=="STOPPED" else
            "HALTED" if record["state"]=="HALTED" else
            "STALE_HEARTBEAT" if age>stale_seconds else "RECENT_HEARTBEAT_UNVERIFIED")
    return {"status":status,"last_state":record["state"],
            "stale_after_seconds":stale_seconds,
            "last_update_utc":stamp.isoformat(),
            "successful_cycles":record.get("successful_cycles"),
            "age_seconds":round(age),
            "notice":"Heartbeat cannot independently prove a process is still running."}
