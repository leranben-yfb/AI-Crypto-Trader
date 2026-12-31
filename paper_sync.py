"""One-shot read-only Coinbase -> shadow journal -> durable paper ledger sync.

No exchange order endpoints or trade-enabled keys. The dependency (client)
is used exclusively by market_snapshot and collect_history read requests.
All paper positions/fills exist only in a local SQLite database.

Checkpoint the exact fetched market history before paper processing. A failed
collection or missing candle leaves the persisted ledger unchanged.
"""
from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from crypto_market import market_snapshot
from historical_data import collect_history, save_history
from shadow_journal import exclusive_lock, record_snapshot, load_journal
from durable_paper_bridge import update_paper_ledger
from persistent_paper import PaperLedger


def synchronize_once(client, *, keyless_journal: Path = Path("runtime/shadow_decisions.json"),
                     ledger_path: Path = Path("runtime/paper_account.sqlite"),
                     history_path: Path = Path("runtime/paper_sync_latest_history.json"),
                     paper_equity: str = "10000", lookback_days: int = 2,
                     as_of: int | None = None) -> dict:
    """Collect forward observations, then catch up existing hypothetical ledger.

    A lock spanning ALL operations makes multiple sync processes fail closed.
    Existing shadow monitor must NOT run concurrently against this journal.
    """
    if not 1 <= lookback_days <= 7:
        raise ValueError("Only 1–7 days allowed for read-only paper sync")
    now = int(datetime.now(timezone.utc).timestamp()) if as_of is None else as_of
    if not isinstance(now, int) or now <= 0:
        raise ValueError("Invalid observation reference time")
    keyless_journal = Path(keyless_journal)
    with exclusive_lock(ledger_path):
        # Shadow decisions are written under their own short-lived lock;
        # this outer lock protects against a second synchronized writer.
        # The existing standalone shadow monitor is not part of this group:
        # do not launch both on the same journal.
        snapshot = market_snapshot(client)
        if snapshot.get("mode") == "READ_ONLY_RESEARCH" and snapshot.get("data_usable_for_research") is False:
            # After a verified exchange closure or late venue publication,
            # indicators can be unavailable. No synthetic FLAT signal is
            # recorded. Still collect genuine completed candles and advance
            # a strictly flat paper account when data permits.
            data_reason = [
                tf + ":" + str((state.get("quality") or {}).get("reason", "UNKNOWN"))
                for tf, state in snapshot.get("timeframes", {}).items()
                if not (state.get("quality") or {}).get("ok")
            ]
            observation = {"status": "DATA_UNUSABLE_NOT_RECORDED",
                           "entry": {"bar_close_utc": None, "action": None,
                                     "reasons": data_reason,
                                     "observed_trends": None}}
        else:
            observation = record_snapshot(keyless_journal, snapshot)
        history = collect_history(client, as_of=now, days=lookback_days)
        save_history(history, history_path)
        with PaperLedger(ledger_path, starting_equity=paper_equity) as paper:
            result = update_paper_ledger(history, load_journal(keyless_journal), paper)
        return {
            "mode": "READ_ONLY_PAPER_SYNC_ONCE",
            "research_scan": {
                "status": observation["status"],
                "bar_close_utc": observation["entry"]["bar_close_utc"],
                "action": observation["entry"]["action"],
                "reasons": observation["entry"].get("reasons", []),
                "observed_trends": observation["entry"].get("observed_trends"),
            },
            "market_history_checkpoint": str(history_path),
            "historical_candles_processed_this_run": result["historical_candles_processed_this_run"],
            "confirmed_nontradable_15m_candles_skipped": result.get("confirmed_nontradable_15m_candles_skipped",0),
            "signal_handling": result["observed_signal_handling"],
            "ledger": result["ledger"],
            "new_fill_events": result["new_fill_events"],
            "warning": "Research/PAPER ONLY. No exchange order submission. Stops are modeled, not protective exchange orders."
        }
