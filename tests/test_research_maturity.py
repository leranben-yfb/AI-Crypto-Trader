"""Readiness report never authorizes futures orders, even with large samples."""
import unittest
from copy import deepcopy

from research_maturity import research_maturity


def fixtures(n=5,trades=0,funding_hours=1):
    health={"mode":"LOCAL_PAPER_INSPECTION_ONLY",
            "paper":{"hypothetical_account":{"closed_trades":trades,"has_position":False}},
            "expected_candle":{"status":"UP_TO_DATE"},
            "shadow":{"missed_15m_observation_periods":0},
            "monitor_heartbeat":{"status":"STOPPED"}}
    gates={"mode":"OBSERVED_SIGNAL_GATE_AUDIT_ONLY",
           "total_observed_decisions":n,
           "actions":{"FLAT":n,"WATCH_LONG":0,"WATCH_SHORT":0},
           "flat_reason_counts":{"4-hour trend is mixed":n},
           "latest_observation":{"observed_trends":{"15m":"MIXED"}}}
    funding={"mode":"OBSERVED_FINAL_FUNDING_ONLY",
             "observed_final_hours":funding_hours}
    return health,gates,funding


class ResearchMaturityTests(unittest.TestCase):
    def test_realistic_low_sample_blocks_readiness(self):
        result=research_maturity(*fixtures())
        self.assertEqual(result["status"],"INSUFFICIENT_FORWARD_EVIDENCE")
        self.assertFalse(result["trade_authorized"])
        self.assertIn("enough_closed_paper_trades",result["unmet_research_targets"])
        self.assertEqual(result["monitor_heartbeat_at_inspection"],"STOPPED")

    def test_even_all_sample_targets_met_never_authorizes_trading(self):
        result=research_maturity(*fixtures(n=250,trades=31,funding_hours=25))
        self.assertEqual(result["status"],"SAMPLE_TARGETS_MET_MANUAL_REVIEW_ONLY")
        self.assertIs(result["trade_authorized"],False)

    def test_missing_data_is_a_blocker(self):
        h,g,f=fixtures(n=250,trades=31,funding_hours=25)
        h["expected_candle"]["status"]="CANDLE_BEHIND"
        h["shadow"]["missed_15m_observation_periods"]=2
        result=research_maturity(h,g,f)
        self.assertIn("paper_data_current_at_inspection",result["unmet_research_targets"])
        self.assertIn("no_missing_observation_periods",result["unmet_research_targets"])

    def test_open_position_is_never_certified_by_samples(self):
        h,g,f=fixtures(n=250,trades=31,funding_hours=25)
        h["paper"]["hypothetical_account"]["has_position"]=True
        result=research_maturity(h,g,f)
        self.assertIn("paper_position_fully_reconciled",result["unmet_research_targets"])

    def test_malformed_action_count_fails(self):
        h,g,f=fixtures()
        g["actions"]["WATCH_LONG"]=1
        with self.assertRaisesRegex(ValueError,"reconcile"):
            research_maturity(h,g,f)

    def test_invalid_thresholds_fail(self):
        for value in (0,-1,True):
            with self.subTest(value=value),self.assertRaises(ValueError):
                research_maturity(*fixtures(),min_closed_paper_trades=value)

    def test_cannot_use_nonresearch_inputs(self):
        h,g,f=fixtures()
        h["mode"]="LIVE_EXCHANGE_ACCOUNT"
        with self.assertRaises(ValueError):
            research_maturity(h,g,f)


if __name__=="__main__":
    unittest.main()
