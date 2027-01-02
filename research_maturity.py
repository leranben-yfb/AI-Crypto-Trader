"""Conservative offline BTC research maturity summary, NEVER live permission.

The thresholds below are research sampling targets, not statistically
sufficient evidence of an edge or a substitute for exchange-side protections.
No Coinbase access, no order endpoints, no modification to paper records.
"""
from __future__ import annotations


def research_maturity(health: dict, gates: dict, funding: dict, *,
                      min_signal_observations: int = 200,
                      min_closed_paper_trades: int = 30,
                      min_unique_final_funding_hours: int = 24,
                      min_recent_contiguous_observations: int = 8) -> dict:
    for value in (min_signal_observations,min_closed_paper_trades,
                  min_unique_final_funding_hours,min_recent_contiguous_observations):
        if type(value) is not int or value < 1:
            raise ValueError("Invalid research sample threshold")
    if health.get("mode")!="LOCAL_PAPER_INSPECTION_ONLY":
        raise ValueError("Invalid paper health source")
    if gates.get("mode")!="OBSERVED_SIGNAL_GATE_AUDIT_ONLY":
        raise ValueError("Invalid signal research source")
    if funding.get("mode")!="OBSERVED_FINAL_FUNDING_ONLY":
        raise ValueError("Invalid funding research source")
    paper=health.get("paper") or {}
    sim=paper.get("hypothetical_account") or {}
    actions=gates.get("actions") or {}
    observed=gates.get("total_observed_decisions",0)
    trades=sim.get("closed_trades",0)
    funded_hours=funding.get("observed_final_hours",0)
    current_source_observed=gates.get("current_source_observed_decisions",0)
    current_source_streak=gates.get("latest_contiguous_current_source_decisions",0)
    current_source_trades=gates.get("current_source_closed_paper_trades",0)
    if any(type(n) is not int or n < 0 for n in (observed,trades,funded_hours,current_source_observed,current_source_streak,current_source_trades)):
        raise ValueError("Invalid sample sizes")
    if sum(actions.get(a,0) for a in ("FLAT","WATCH_LONG","WATCH_SHORT"))!=observed:
        raise ValueError("Observed actions and total do not reconcile")
    # A malformed research audit must never manufacture a current-model
    # sampling milestone, even if the aggregate counts look convincing.
    current_actions=gates.get("current_source_observed_actions")
    if (current_source_observed>observed or current_source_streak>current_source_observed
            or current_source_trades>trades):
        raise ValueError("Current source observation totals do not reconcile")
    if current_actions is not None:
        if not isinstance(current_actions,dict) or any(
                type(current_actions.get(action)) is not int or current_actions[action]<0
                for action in ("FLAT","WATCH_LONG","WATCH_SHORT")):
            raise ValueError("Invalid current source action counts")
        if sum(current_actions[action] for action in ("FLAT","WATCH_LONG","WATCH_SHORT"))!=current_source_observed:
            raise ValueError("Current source actions do not reconcile")
    if health.get("monitor_heartbeat") is None:
        heartbeat="NOT_INSPECTED"
    else:
        heartbeat=health["monitor_heartbeat"].get("status","UNKNOWN")
    checks={
        "enough_actual_observed_signal_decisions":{
            "met":observed>=min_signal_observations,
            "observed":observed,"research_target":min_signal_observations},
        "enough_current_code_source_observed_decisions":{
            "met":current_source_observed>=min_signal_observations,
            "observed":current_source_observed,"research_target":min_signal_observations,
            "notice":"Only observations whose recorded model/market/risk source SHA256 agrees with the currently checked-out research code. Old or unknown source eras do not qualify."},
        "recent_current_code_source_contiguous_streak":{
            "met":current_source_streak>=min_recent_contiguous_observations,
            "observed":current_source_streak,"research_target":min_recent_contiguous_observations,
            "notice":"Consecutive, genuinely observed 15m decisions belonging to the current source revision; old-source or missing decisions reset the streak."},
        "enough_closed_paper_trades":{
            "met":trades>=min_closed_paper_trades,
            "observed":trades,"research_target":min_closed_paper_trades},
        "enough_current_source_closed_paper_trades":{
            "met":current_source_trades>=min_closed_paper_trades,
            "observed":current_source_trades,"research_target":min_closed_paper_trades,
            "notice":"Completed actual local simulated fills linked through their recorded entry intent to a genuinely observed source-coded strategy decision. Unknown and prior-source trades cannot qualify."},
        "enough_unique_final_funding_hours":{
            "met":funded_hours>=min_unique_final_funding_hours,
            "observed":funded_hours,"research_target":min_unique_final_funding_hours},
        "paper_data_current_at_inspection":{
            "met":health.get("expected_candle",{}).get("status") in ("UP_TO_DATE","CLOSE_WITHIN_GRACE","VENUE_CLOSED_SCHEDULED"),
            "observed":health.get("expected_candle",{}).get("status"),
            "notice":"A candle within the configured publication grace is not overdue; confirmed venue maintenance has no expected tradable bars. Unexplained late candles still fail."},
        "recent_contiguous_observation_streak":{
            "met":type(health.get("shadow",{}).get("latest_contiguous_observed_15m_candles")) is int
                  and health["shadow"]["latest_contiguous_observed_15m_candles"]>=min_recent_contiguous_observations,
            "observed":health.get("shadow",{}).get("latest_contiguous_observed_15m_candles"),
            "research_target":min_recent_contiguous_observations,
            "notice":"Requires consecutive observed closed 15m candles; prior missed periods are still reported separately."},
    }
    open_position=sim.get("has_position")
    if open_position is not False:
        checks["paper_position_fully_reconciled"]={
            "met":False,
            "observed":"OPEN_OR_UNKNOWN",
            "notice":"Research gate does not certify open-position settlement."}
    failed=[name for name,item in checks.items() if not item["met"]]
    return {
        "mode":"OFFLINE_BTC_RESEARCH_MATURITY_ONLY",
        "status":"INSUFFICIENT_FORWARD_EVIDENCE" if failed else "SAMPLE_TARGETS_MET_MANUAL_REVIEW_ONLY",
        "trade_authorized":False,
        "checks":checks,
        "unmet_research_targets":failed,
        "observed_action_counts":actions,
        "current_source_observed_actions":gates.get("current_source_observed_actions"),
        "current_source_closed_paper_trades":current_source_trades,
        "current_source_sha256":gates.get("current_source_sha256"),
        "historic_unknown_code_source_decisions":gates.get("legacy_without_source_fingerprint"),
        "historic_distinct_code_source_revisions":gates.get("research_code_eras_observed"),
        "most_common_flat_blockers":list(gates.get("flat_reason_counts",{}).items())[:5],
        "latest_observed_trends":(gates.get("latest_observation") or {}).get("observed_trends"),
        "monitor_heartbeat_at_inspection":heartbeat,
        "historic_missing_15m_observation_periods":health.get("shadow",{}).get("missed_15m_observation_periods"),
        "important":"Sample counts are NOT proof of strategy profitability. Even all targets met never grant order permission. Real execution/reconciliation, exchange margin/liquidation, funding cash settlement, multi-regime OOS validation and independent review remain required."
    }
