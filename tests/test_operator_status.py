"""One-click BTC status is offline, read-only, and does not stop monitor."""
import io
import json
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from operator_status import operator_status, format_operator_status
from persistent_paper import PaperLedger


class OperatorStatusTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.root=Path(self.tmp.name)
        self.ledger=self.root/"paper.sqlite"
        self.journal=self.root/"shadow.json"
        self.funding=self.root/"funding.json"
        self.heartbeat=self.root/"heartbeat.json"

    def tearDown(self):
        self.tmp.cleanup()

    def inspect(self):
        return operator_status(ledger=self.ledger,journal=self.journal,
                               funding_journal=self.funding,heartbeat=self.heartbeat)

    def test_no_ledger_does_not_create_any_files(self):
        report=self.inspect()
        self.assertFalse(report["trade_authorized"])
        self.assertEqual(report["genuine_closed_forward_paper_trades"],0)
        self.assertEqual(report["current_code_closed_forward_paper_trades"],0)
        self.assertEqual(report["research_readiness"],"INSUFFICIENT_FORWARD_EVIDENCE")
        self.assertEqual(list(self.root.iterdir()),[])

    def test_initialized_account_is_not_modified(self):
        with PaperLedger(self.ledger):
            pass
        original=self.ledger.read_bytes()
        out=self.inspect()
        self.assertEqual(out["genuine_closed_forward_paper_trades"],0)
        self.assertEqual(self.ledger.read_bytes(),original)

    def test_genuine_observed_4h_1h_15m_breakdown_is_in_status(self):
        from datetime import datetime,timezone
        from research_fingerprint import research_source_fingerprint
        def observation(t, hourly, tactical):
            return {
                "bar_close_unix":t,
                "bar_close_utc":datetime.fromtimestamp(t,timezone.utc).isoformat(),
                "observed_utc":datetime.fromtimestamp(t+5,timezone.utc).isoformat(),
                "research_only":True,
                "research_source_sha256":research_source_fingerprint(),
                "action":"FLAT","reasons":["No full 4h trend confirmation"],
                "observed_trends":{"4h":"BULL","1h":hourly,
                                   "15m":tactical,"1d":"MIXED"}}
        self.journal.write_text(json.dumps({"schema":1,"entries":[
            observation(900,"MIXED","BEAR"),
            observation(1800,"BULL","MIXED")]}),encoding="utf-8")
        report=self.inspect()
        near=report["current_code_trend_gate_evidence"]
        self.assertEqual(near["neither_1h_nor_15m_confirm"],1)
        self.assertEqual(near["only_1h_confirms_4h"],1)
        self.assertEqual(near["both_confirm_4h"],0)
        self.assertEqual(report["current_code_observed_signals"],2)
        self.assertEqual(report["current_code_watch_long"],0)
        output=format_operator_status(report)
        self.assertIn("Current-code confirmation:",output)
        self.assertIn("1h only 1",output)
        self.assertFalse(report["trade_authorized"])

    def test_last_real_simulated_short_is_presented_in_status(self):
        from crypto_market import Bar
        from paper_simulator import PaperOrder
        from decimal import Decimal
        d=Decimal
        def bar(t,o=100,h=104,l=96,c=100):
            return Bar(t,d(str(o)),d(str(h)),d(str(l)),d(str(c)),d("100"))
        with PaperLedger(self.ledger) as paper:
            paper.enqueue_observed(PaperOrder("SHORT",1,d("110"),d("90")),
                                   signal_close=900,observed_ts=905,signal_id="example-short")
            paper.advance(bar(900))
            paper.advance(bar(1800))
            paper.advance(bar(2700,o=100,h=101,l=89,c=92))
        output=self.inspect()
        trade=output["last_completed_simulated_paper_trade"]
        self.assertIsNotNone(trade)
        self.assertEqual(trade["side"],"SHORT")
        self.assertEqual(trade["exit_reason"],"TARGET")
        self.assertEqual(output["genuine_closed_forward_paper_trades"],1)
        self.assertIn("Last completed paper trade: SHORT",format_operator_status(output))
        self.assertFalse(output["trade_authorized"])

    def test_trade_report_windows_launcher_does_not_touch_monitor(self):
        path=Path(__file__).resolve().parents[1]/"ELMS-Trades.cmd"
        script=path.read_text(encoding="utf-8").lower()
        self.assertIn("run_paper_trade_review.py",script)
        self.assertNotIn("git pull",script)
        self.assertNotIn("run_research_session.py",script)
        self.assertNotIn("create_order",script)

    def test_live_futures_flow_is_explicitly_not_verified_until_stream_active(self):
        result=self.inspect()
        self.assertEqual(result["public_futures_order_flow"]["status"],"NOT_STARTED")
        formatted=format_operator_status(result)
        self.assertIn("Live same-contract futures flow: NOT_STARTED",formatted)
        self.assertIn("Live public flow risk flags:",formatted)
        self.assertFalse(result["trade_authorized"])

    def test_no_signal_falsification_or_monitor_status_guessing(self):
        out=self.inspect()
        self.assertEqual(out["all_time_observed_15m_signals"],0)
        self.assertEqual(out["current_code_observed_signals"],0)
        self.assertFalse(out["trade_authorized"])
        self.assertIn("not proof process is alive",format_operator_status(out))

    def test_zero_win_rate_is_not_unknown(self):
        out=self.inspect()
        out["paper_win_rate_pct"]="0"
        out["modeled_closed_trade_net_pnl_usd"]="0"
        formatted=format_operator_status(out)
        self.assertIn("Simulated win rate: 0",formatted)
        self.assertIn("P&L (USD): 0",formatted)

    def test_json_cli_can_run_without_coinbase_or_creating_ledger(self):
        import run_operator_status
        with patch("sys.argv",["run_operator_status.py","--json",
                    "--ledger",str(self.ledger),"--journal",str(self.journal),
                    "--funding-journal",str(self.funding),
                    "--heartbeat",str(self.heartbeat)]), \
             patch("sys.stdout",new_callable=io.StringIO) as buf:
            self.assertEqual(run_operator_status.main(),0)
        result=json.loads(buf.getvalue())
        self.assertEqual(result["mode"],"ELMS_LOCAL_READ_ONLY_OPERATOR_STATUS")
        self.assertFalse(self.ledger.exists())

    def test_malformed_report_is_refused(self):
        with self.assertRaisesRegex(ValueError,"offline ELMS"):
            format_operator_status({"mode":"BROKER_ACCOUNT"})

    def test_launcher_has_no_update_or_order_commands(self):
        script=(Path(__file__).resolve().parents[1]/"ELMS-Status.cmd").read_text(encoding="utf-8").lower()
        self.assertIn("run_operator_status.py",script)
        self.assertNotIn("git pull",script)
        self.assertNotIn("create_order",script)
        self.assertNotIn("run_research_session.py",script)

    def test_offline_status_module_exposes_no_broker_adapter(self):
        import operator_status
        self.assertFalse(hasattr(operator_status,"RESTClient"))
        self.assertFalse(hasattr(operator_status,"create_order"))
        self.assertFalse(hasattr(operator_status,"PaperLedger"))


if __name__=="__main__":
    unittest.main()
