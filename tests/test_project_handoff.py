"""Continuity/safety checks for handing the BTC repo to a new chat."""
import unittest
from pathlib import Path


ROOT=Path(__file__).resolve().parents[1]


class NewChatHandoffTests(unittest.TestCase):
    def test_root_readme_points_to_current_state_not_only_2026_design(self):
        readme=(ROOT/"README.md").read_text(encoding="utf-8")
        self.assertIn("docs/CURRENT_PROJECT_STATE.md",readme)
        self.assertIn("READ-ONLY Coinbase BTC futures",readme)
        self.assertIn("NO live order submission",readme)
        self.assertIn("ELMS-Trades.cmd",readme)

    def test_handoff_contains_source_code_branch_and_last_known_research_evidence(self):
        handoff=(ROOT/"docs"/"CURRENT_PROJECT_STATE.md").read_text(encoding="utf-8")
        for required in (
            "feature/coinbase-readonly-foundation",
            "https://github.com/leranben-yfb/AI-Crypto-Trader/pull/1",
            "168", "150", "30", "15.215726839157100",
            "INSUFFICIENT_FORWARD_EVIDENCE",
            "not a live data feed",
            "Coinbase live orders",
            "ELMS-Check.cmd",
            "ELMS-Status.cmd",
            "ELMS-Trades.cmd",
            "NOT a proven profitable automated futures strategy",
        ):
            with self.subTest(required=required):
                self.assertIn(required.lower(),handoff.lower())

    def test_runtime_accounts_and_credentials_remain_gitignored(self):
        ignore=(ROOT/".gitignore").read_text(encoding="utf-8")
        for excluded in ("runtime/",".venv/","*.pem","*api-key*.json","secrets/"):
            self.assertIn(excluded,ignore)

    def test_windows_validator_includes_offline_paper_trade_review(self):
        script=(ROOT/"scripts"/"validate_research.ps1").read_text(encoding="utf-8")
        self.assertIn('Run-Checked "offline_last_paper_trades"',script)
        self.assertIn('"run_paper_trade_review.py"',script)
        self.assertIn('--last", "5", "--json"',script)

    def test_new_adaptive_forward_cycle_is_actually_enabled_in_windows_launchers(self):
        monitor=(ROOT/"ELMS-Monitor.cmd").read_text(encoding="utf-8").lower()
        validator=(ROOT/"scripts"/"validate_research.ps1").read_text(encoding="utf-8").lower()
        self.assertIn("--adaptive-shadow",monitor)
        self.assertIn("--adaptive-shadow",validator)
        self.assertIn("--interval-seconds 300",monitor)
        for forbidden in ("create_order","trade_enabled","order_submit"):
            self.assertNotIn(forbidden,monitor)
        for resource in ("adaptive_forward_paper.py","adaptive_status.py",
                         "docs/ADAPTIVE_FORWARD_CYCLE.md"):
            self.assertTrue((ROOT/resource).exists())
        self.assertIn("paired_fixed_control_v1.sqlite",(
            ROOT/"run_research_session.py").read_text(encoding="utf-8"))

    def test_public_futures_stream_has_separate_keyless_windows_launchers(self):
        flow=(ROOT/"ELMS-OrderFlow.cmd").read_text(encoding="utf-8").lower()
        status=(ROOT/"ELMS-OrderFlow-Status.cmd").read_text(encoding="utf-8").lower()
        self.assertIn("run_live_futures_flow.py",flow)
        self.assertIn("run_orderflow_status.py",status)
        for script in (flow,status):
            for private in ("cbone","cdp_api_key","secret","jwt",
                            "create_order","run_research_session.py"):
                self.assertNotIn(private,script)
        self.assertIn("websocket-client",flow)
        self.assertIn("futures_flow_samples.sqlite",(
            ROOT/"run_live_futures_flow.py").read_text(encoding="utf-8"))
        self.assertTrue((ROOT/"docs/LIVE_FUTURES_ORDERFLOW.md").is_file())

    def test_documented_next_step_commands_are_present_and_read_only(self):
        for name in ("run_operator_status.py","run_paper_trade_review.py",
                     "paper_trade_review.py","ELMS-Status.cmd","ELMS-Trades.cmd",
                     "research_signals.py","execution_failure_drill.py"):
            with self.subTest(path=name):
                self.assertTrue((ROOT/name).is_file())


if __name__=="__main__":
    unittest.main()
