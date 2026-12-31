"""Offline BTC research maturity and actual signal-blocker audit.

No Coinbase API call, no private key, no broker positions, and NO live orders.
"""
import argparse
import json
from pathlib import Path

from final_funding_journal import read_history, funding_summary
from forward_paper_audit import audit_forward_paper
from paper_health import local_health
from research_maturity import research_maturity
from signal_gate_audit import summarize_signal_gates


def readiness_report(*, ledger: Path, journal: Path,
                     funding_journal: Path, heartbeat: Path) -> dict:
    health=local_health(ledger,journal,heartbeat_path=heartbeat)
    gates=summarize_signal_gates(journal)
    funding=funding_summary(read_history(funding_journal))
    forward=audit_forward_paper(ledger)
    report=research_maturity(health,gates,funding)
    # Separate SQLite reads can observe advancing paper state if a monitor
    # runs concurrently; fail closed instead of claiming inconsistent evidence.
    snapshot_closed=((health.get("paper") or {}).get("hypothetical_account") or {}).get("closed_trades")
    if snapshot_closed is not None and snapshot_closed != forward["closed_trades"]:
        raise ValueError("Paper health and independent fill journal disagree; rerun when monitoring is stopped")
    report["genuine_forward_paper_evidence"]={
        "status":forward["status"],
        "closed_trades":forward["closed_trades"],
        "closed_trade_net_pnl_usd":forward.get("closed_trade_net_pnl_usd"),
        "win_rate_pct":forward.get("win_rate_pct"),
        "win_rate_wilson_95pct":forward.get("win_rate_wilson_95pct"),
        "trade_authorized":False,
        "warning":"Local hypothetical fills only; no actual Coinbase execution, financing or liquidation. Never establishes a profitable trading edge."
    }
    return report


def main():
    p=argparse.ArgumentParser(description="Offline BTC research/data-readiness diagnostic")
    p.add_argument("--ledger",type=Path,default=Path("runtime/paper_account.sqlite"))
    p.add_argument("--journal",type=Path,default=Path("runtime/shadow_decisions.json"))
    p.add_argument("--funding-journal",type=Path,default=Path("runtime/btc_final_funding.json"))
    p.add_argument("--heartbeat",type=Path,default=Path("runtime/paper_monitor_heartbeat.json"))
    a=p.parse_args()
    print(json.dumps(readiness_report(ledger=a.ledger,journal=a.journal,
       funding_journal=a.funding_journal,heartbeat=a.heartbeat),indent=2))
    return 0

if __name__=="__main__":
    raise SystemExit(main())
