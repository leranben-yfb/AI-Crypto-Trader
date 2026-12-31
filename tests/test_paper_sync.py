"""Verify no trade APIs and atomic/fail-closed one-shot sync orchestration."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from paper_sync import synchronize_once


def observation(status="RECORDED"):
    return {"status": status,
            "entry": {"bar_close_utc": "2026-12-31T17:30:00+00:00",
                      "action": "FLAT"}}


class PaperSyncTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.base = Path(self.temp.name)
        self.kw = {
            "keyless_journal": self.base / "shadow.json",
            "ledger_path": self.base / "paper.sqlite",
            "history_path": self.base / "candles.json",
            "as_of": 1798738800,  # deterministic UTC observation reference
        }

    def tearDown(self):
        self.temp.cleanup()

    def test_sync_calls_research_then_history_then_persistent_paper(self):
        calls = []
        client = Mock()
        with patch("paper_sync.market_snapshot", side_effect=lambda c: calls.append("market") or {}) as market, \
             patch("paper_sync.record_snapshot", side_effect=lambda path, snap: calls.append("record") or observation()), \
             patch("paper_sync.collect_history", side_effect=lambda c, **kw: calls.append("collect") or {"timeframes": {}}), \
             patch("paper_sync.save_history", side_effect=lambda h, p: calls.append("save")), \
             patch("paper_sync.load_journal", side_effect=lambda p: calls.append("load") or {"schema": 1, "entries": []}), \
             patch("paper_sync.PaperLedger") as ledger_type, \
             patch("paper_sync.update_paper_ledger") as replay:
            ledger = ledger_type.return_value.__enter__.return_value
            replay.return_value = {
                "historical_candles_processed_this_run": 0,
                "observed_signal_handling": {}, "ledger": {"last_bar_start": 1},
                "new_fill_events": []
            }
            result = synchronize_once(client, **self.kw)
            self.assertEqual(result["mode"], "READ_ONLY_PAPER_SYNC_ONCE")
            self.assertEqual(calls, ["market", "record", "collect", "save", "load"])
            market.assert_called_once_with(client)
            replay.assert_called_once()
            self.assertIs(replay.call_args.args[2], ledger)

    def test_unusable_post_maintenance_indicators_never_create_flat_signal(self):
        snap={"mode":"READ_ONLY_RESEARCH","data_usable_for_research":False,
              "timeframes":{"15m":{"quality":{"ok":False,
                  "reason":"insufficient_contiguous_history"}}}}
        with patch("paper_sync.market_snapshot",return_value=snap), \
             patch("paper_sync.record_snapshot") as record, \
             patch("paper_sync.collect_history",return_value={"timeframes":{}}), \
             patch("paper_sync.save_history"), \
             patch("paper_sync.load_journal",return_value={"schema":1,"entries":[]}), \
             patch("paper_sync.PaperLedger") as ledger_type, \
             patch("paper_sync.update_paper_ledger",return_value={
                 "historical_candles_processed_this_run":1,
                 "confirmed_nontradable_15m_candles_skipped":4,
                 "observed_signal_handling":{},
                 "ledger":{"simulator":{"equity_usd":"10000","has_position":False}},
                 "new_fill_events":[]}) as replay:
            result=synchronize_once(Mock(),**self.kw)
        record.assert_not_called()
        replay.assert_called_once()
        self.assertIsNone(result["research_scan"]["action"])
        self.assertEqual(result["research_scan"]["status"],"DATA_UNUSABLE_NOT_RECORDED")
        self.assertEqual(result["confirmed_nontradable_15m_candles_skipped"],4)

    def test_failed_candle_fetch_never_opens_ledger(self):
        with patch("paper_sync.market_snapshot", return_value={}), \
             patch("paper_sync.record_snapshot", return_value=observation()), \
             patch("paper_sync.collect_history", side_effect=ValueError("missing candle")), \
             patch("paper_sync.PaperLedger") as ledger:
            with self.assertRaisesRegex(ValueError, "missing candle"):
                synchronize_once(Mock(), **self.kw)
            ledger.assert_not_called()

    def test_lock_prevents_parallel_synchronizers(self):
        from shadow_journal import exclusive_lock
        with exclusive_lock(self.kw["ledger_path"]):
            with self.assertRaises(FileExistsError):
                synchronize_once(Mock(), **self.kw)

    def test_rejects_unbounded_history(self):
        with self.assertRaises(ValueError):
            synchronize_once(Mock(), lookback_days=60, **self.kw)

    def test_no_trade_apis_in_sync_module(self):
        import paper_sync
        import run_paper_sync_once
        for mod in (paper_sync, run_paper_sync_once):
            self.assertFalse(hasattr(mod, "create_order"))
            self.assertFalse(hasattr(mod, "RESTClient"))


if __name__ == "__main__":
    unittest.main()
