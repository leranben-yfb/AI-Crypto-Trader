"""Do not disclose raw SDK error messages in local monitor failure diagnostics."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock,patch

from monitor_failure_report import record_monitor_failure,failure_code
from paper_heartbeat import inspect_heartbeat
from run_research_session import run_research_session


class MonitorFailureTests(unittest.TestCase):
    def test_safe_known_error_code(self):
        self.assertEqual(failure_code(ValueError("Conflicting overlapping market candle")),
                         "ARCHIVE_CANDLE_CONFLICT")

    def test_untrusted_error_text_is_not_logged(self):
        with tempfile.TemporaryDirectory() as tmp:
            beat=Path(tmp)/"heartbeat.json"
            path=record_monitor_failure(beat,stage="paper_market_sync",
                                        error=RuntimeError("secret=DO_NOT_PRINT"),
                                        cycle=2)
            data=json.loads(path.read_text(encoding="utf-8"))
            self.assertNotIn("DO_NOT_PRINT",path.read_text(encoding="utf-8"))
            self.assertEqual(data["failed_stage"],"paper_market_sync")
            self.assertEqual(data["last_completed_scan_count"],2)
            self.assertFalse(data["trade_authorized"])

    def test_failed_sync_records_stage_and_marks_halted(self):
        with tempfile.TemporaryDirectory() as tmp:
            beat=Path(tmp)/"heartbeat.json"
            with patch("run_research_session.synchronize_once",
                       side_effect=ValueError("Refusing to journal a trading candidate with stale or incomplete market data")):
                with self.assertRaises(ValueError):
                    run_research_session(Mock(),max_cycles=1,
                        heartbeat_path=beat,funding_path=Path(tmp)/"fund.json",
                        emit=lambda *args,**kwargs:None)
            data=json.loads((Path(tmp)/"research_last_failure.json").read_text())
            self.assertEqual(data["error_code"],"MARKET_DATA_QUALITY_GATE")
            self.assertEqual(data["failed_stage"],"paper_market_sync")
            self.assertEqual(inspect_heartbeat(beat)["status"],"HALTED")

    def test_no_exchange_order_api(self):
        import monitor_failure_report
        self.assertFalse(hasattr(monitor_failure_report,"RESTClient"))
        self.assertFalse(hasattr(monitor_failure_report,"create_order"))

if __name__=="__main__":
    unittest.main()
