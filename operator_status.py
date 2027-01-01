"""Compact operator status from genuine LOCAL paper/funding/signal research.

No Coinbase SDK, no keys, no writes or broker orders. A snapshot cannot prove
the monitor process is alive; it reports only the last saved heartbeat.
"""
from __future__ import annotations

from pathlib import Path
import json
from monitor_failure_report import STAGES

from run_research_readiness import readiness_report


def operator_status(*, ledger: Path=Path("runtime/paper_account.sqlite"),
                    journal: Path=Path("runtime/shadow_decisions.json"),
                    funding_journal: Path=Path("runtime/btc_final_funding.json"),
                    heartbeat: Path=Path("runtime/paper_monitor_heartbeat.json")) -> dict:
    report=readiness_report(ledger=ledger,journal=journal,
                            funding_journal=funding_journal,heartbeat=heartbeat)
    last_halt=None
    if report["monitor_heartbeat_at_inspection"]=="HALTED":
        file=Path(heartbeat).with_name("research_last_failure.json")
        if file.exists():
            details=json.loads(file.read_text(encoding="utf-8"))
            if (details.get("mode")=="ELMS_LOCAL_REDACTED_RESEARCH_FAILURE"
                    and details.get("failed_stage") in STAGES
                    and isinstance(details.get("error_code"),str)):
                last_halt={"stage":details["failed_stage"],
                           "code":details["error_code"]}
    signal=report["observed_action_counts"]
    source=report.get("current_source_observed_actions") or {}
    paper=report["genuine_forward_paper_evidence"]
    proximity=report["observed_trend_gate_proximity"]["current_code"]
    return {
        "mode":"ELMS_LOCAL_READ_ONLY_OPERATOR_STATUS",
        "trade_authorized":False,
        "research_readiness":report["status"],
        "last_saved_monitor_heartbeat":report["monitor_heartbeat_at_inspection"],
        "last_sanitized_monitor_failure":last_halt,
        "all_time_observed_15m_signals":sum(signal.values()),
        "all_time_watch_long":signal.get("WATCH_LONG",0),
        "all_time_watch_short":signal.get("WATCH_SHORT",0),
        "current_code_observed_signals":report["checks"]["enough_current_code_source_observed_decisions"]["observed"],
        "current_code_watch_long":source.get("WATCH_LONG",0),
        "current_code_watch_short":source.get("WATCH_SHORT",0),
        "current_code_trend_gate_evidence":{
            "complete_diagnostics":proximity["complete_trend_diagnostics"],
            "unknown_diagnostics":proximity["unknown_trend_diagnostics"],
            "4h_bull":proximity["dominant_4h_bull"],
            "4h_bear":proximity["dominant_4h_bear"],
            "4h_mixed":proximity["dominant_4h_mixed"],
            "neither_1h_nor_15m_confirm":proximity["neither_1h_nor_15m_aligns"],
            "only_1h_confirms_4h":proximity["only_1h_confirms_4h"],
            "only_15m_confirms_4h":proximity["only_15m_confirms_4h"],
            "both_confirm_4h":proximity["both_1h_15m_align_with_4h"],
            "trend_stage_aligned_but_flat":proximity["trend_stage_aligned_but_flat"],
            "daily_opposes_4h":proximity["daily_opposes_4h"],
        },
        "current_code_consecutive_15m_observations":report["checks"]["recent_current_code_source_contiguous_streak"]["observed"],
        "historic_missing_15m_observation_periods":report.get("historic_missing_15m_observation_periods"),
        "genuine_closed_forward_paper_trades":paper["closed_trades"],
        "current_code_closed_forward_paper_trades":report["forward_trade_code_eras"]["current_source_closed_paper_trades"],
        "modeled_closed_trade_net_pnl_usd":paper.get("closed_trade_net_pnl_usd"),
        "paper_win_rate_pct":paper.get("win_rate_pct"),
        "actual_observed_final_funding_hours":report["checks"]["enough_unique_final_funding_hours"]["observed"],
        "paper_candle_status":report["checks"]["paper_data_current_at_inspection"]["observed"],
        "unmet_research_targets":report["unmet_research_targets"],
        "important":"All fills and P&L are hypothetical. Heartbeat can be stale and does not prove a process is running. No brokerage orders, funding cash accounting, guaranteed stops or trade permission."
    }


def format_operator_status(data: dict) -> str:
    if data.get("mode")!="ELMS_LOCAL_READ_ONLY_OPERATOR_STATUS":
        raise ValueError("Not an offline ELMS status report")
    entries=[
        "ELMS BTC RESEARCH — LOCAL STATUS (NO LIVE ORDERS)",
        "="*55,
        f"Readiness: {data['research_readiness']}",
        f"Last saved monitor heartbeat: {data['last_saved_monitor_heartbeat']} (not proof process is alive)",
        f"Paper candle checkpoint: {data['paper_candle_status']}",
        f"Last halt stage/code: {data.get('last_sanitized_monitor_failure') or 'NOT_APPLICABLE_OR_UNKNOWN'}",
        f"Historical 15m observations: {data['all_time_observed_15m_signals']} "
        f"(long {data['all_time_watch_long']}, short {data['all_time_watch_short']})",
        f"Current code 15m observations: {data['current_code_observed_signals']} "
        f"(long {data['current_code_watch_long']}, short {data['current_code_watch_short']})",
        f"Current code consecutive 15m observations: {data['current_code_consecutive_15m_observations']}",
        "Current-code 4h trend: bull {4h_bull}, bear {4h_bear}, mixed {4h_mixed}".format(**data["current_code_trend_gate_evidence"]),
        "Current-code confirmation: neither {neither_1h_nor_15m_confirm}, 1h only {only_1h_confirms_4h}, 15m only {only_15m_confirms_4h}, both {both_confirm_4h}".format(**data["current_code_trend_gate_evidence"]),
        "Current-code unknown trend diagnostics: {unknown_diagnostics}; daily opposition: {daily_opposes_4h}; trend aligned but FLAT: {trend_stage_aligned_but_flat}".format(**data["current_code_trend_gate_evidence"]),
        f"Historic missing observation periods: {data['historic_missing_15m_observation_periods']}",
        f"Actual observed finalized funding hours: {data['actual_observed_final_funding_hours']}",
        f"Completed simulated forward trades: {data['genuine_closed_forward_paper_trades']}",
        f"Current-code completed simulated trades: {data['current_code_closed_forward_paper_trades']}",
        f"Simulated realized closed-trade net P&L (USD): {data['modeled_closed_trade_net_pnl_usd'] if data['modeled_closed_trade_net_pnl_usd'] is not None else 'UNKNOWN'}",
        f"Simulated win rate: {data['paper_win_rate_pct'] if data['paper_win_rate_pct'] is not None else 'UNKNOWN'}",
        "Real orders: DISABLED. All values are read-only research.",
    ]
    if data["unmet_research_targets"]:
        entries+=["Unmet preliminary research checks: "+", ".join(data["unmet_research_targets"])]
    return "\n".join(entries)
