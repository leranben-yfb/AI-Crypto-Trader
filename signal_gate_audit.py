"""Offline audit of real observed BTC research decisions and their blockers.

Never evaluates synthetic signals, edits the journal, relaxes thresholds, or
implies order-entry permission. Missing trend diagnostics on legacy records
remain explicitly unknown.
"""
from __future__ import annotations
from collections import Counter
import re
from pathlib import Path

from shadow_journal import load_journal
from research_fingerprint import research_source_fingerprint

VALID_ACTIONS={"FLAT","WATCH_LONG","WATCH_SHORT"}
TFS=("15m","1h","4h","1d")


def summarize_signal_gates(journal_path: Path) -> dict:
    entries=load_journal(journal_path)["entries"]
    counts=Counter()
    blocked=Counter()
    trend_states={tf:Counter() for tf in TFS}
    source_fingerprints=Counter()
    legacy_without_source_fingerprint=0
    current_source_sha256=research_source_fingerprint()
    current_source_observations=0
    current_source_actions=Counter()
    current_source_latest_streak=0
    latest_current_close=None
    complete_trend_rows=0
    latest=None
    for row in entries:
        action=row.get("action")
        if action not in VALID_ACTIONS or row.get("research_only") is not True:
            raise ValueError("Invalid non-research decision in journal")
        counts[action]+=1
        reasons=row.get("reasons")
        if not isinstance(reasons,list) or any(not isinstance(r,str) for r in reasons):
            raise ValueError("Invalid decision reasons")
        if action=="FLAT":
            for reason in set(reasons):
                blocked[reason]+=1
        signature=row.get("research_source_sha256")
        if signature is None:
            legacy_without_source_fingerprint+=1
        elif not isinstance(signature,str) or re.fullmatch(r"[a-f0-9]{64}",signature) is None:
            raise ValueError("Invalid research source fingerprint")
        else:
            source_fingerprints[signature]+=1
        if signature==current_source_sha256:
            current_source_observations+=1
            current_source_actions[action]+=1
            close_ts=int(row["bar_close_unix"])
            if latest_current_close is not None and close_ts-latest_current_close==900:
                current_source_latest_streak+=1
            else:
                current_source_latest_streak=1
            latest_current_close=close_ts
        else:
            # A different source revision (or pre-fingerprint legacy entry)
            # interrupts the CURRENT version's most-recent contiguous run.
            current_source_latest_streak=0
            latest_current_close=None
        trends=row.get("observed_trends")
        if isinstance(trends,dict) and all(trends.get(tf) in ("BULL","BEAR","MIXED") for tf in TFS):
            complete_trend_rows+=1
            for tf in TFS:
                trend_states[tf][trends[tf]]+=1
        elif trends is not None:
            raise ValueError("Malformed recorded timeframe trend states")
        latest={
            "candle_close_utc":row.get("bar_close_utc"),
            "action":action,
            "reasons":reasons,
            "observed_trends":trends if isinstance(trends,dict) else None
        }
    return {
        "mode":"OBSERVED_SIGNAL_GATE_AUDIT_ONLY",
        "total_observed_decisions":len(entries),
        "actions":{name:counts[name] for name in ("FLAT","WATCH_LONG","WATCH_SHORT")},
        "flat_reason_counts":dict(blocked.most_common()),
        "complete_trend_diagnostic_records":complete_trend_rows,
        "legacy_without_trend_diagnostics":len(entries)-complete_trend_rows,
        "timeframe_trend_counts":{
            tf:{k:trend_states[tf][k] for k in ("BULL","BEAR","MIXED")}
            for tf in TFS
        },
        "research_code_fingerprint_counts":dict(source_fingerprints),
        "legacy_without_source_fingerprint":legacy_without_source_fingerprint,
        "research_code_eras_observed":len(source_fingerprints),
        "current_source_sha256":current_source_sha256,
        "current_source_observed_decisions":current_source_observations,
        "current_source_observed_actions":{
            name:current_source_actions[name] for name in ("FLAT","WATCH_LONG","WATCH_SHORT")
        },
        "latest_contiguous_current_source_decisions":current_source_latest_streak,
        "latest_observation":latest,
        "warning":"Only actually observed read-only signals count. Missing monitoring periods are not FLAT, old entries without trends are UNKNOWN, and WATCH signals do not establish a profitable edge or trade authorization."
    }
