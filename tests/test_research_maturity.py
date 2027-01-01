"""Readiness report never authorizes futures orders, even with large samples."""
import unittest
from copy import deepcopy

from research_maturity import research_maturity


def fixtures(n=5,trades=0,funding_hours=1):
    health={"mode":"LOCAL_PAPER_INSPECTION_ONLY",
            "paper":{"hypothetical_account":{"closed_trades":trades,"has_position":False}},
            "expected_candle":{"status":"UP_TO_DATE"},
            "shadow":{"missed_15m_observation_periods":0,
                      "latest_contiguous_observed_15m_candles":8},
            "monitor_heartbeat":{"status":"STOPPED"}}
    gates={"mode":"OBSERVED_SIGNAL_GATE_AUDIT_ONLY",
           "total_observed_decisions":n,
           "current_source_sha256":"a"*64,
           "current_source_observed_decisions":n,
           "current_source_closed_paper_trades":trades,
           "latest_contiguous_current_source_decisions":min(8,n),
           "current_source_observed_actions":{"FLAT":n,"WATCH_LONG":0,"WATCH_SHORT":0},
           "research_code_eras_observed":1,
           "legacy_without_source_fingerprint":0,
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

    def test_candle_within_normal_publication_grace_is_not_a_data_failure(self):
        h,g,f=fixtures(n=250,trades=31,funding_hours=25)
        h["expected_candle"]["status"]="CLOSE_WITHIN_GRACE"
        out=research_maturity(h,g,f)
        self.assertTrue(out["checks"]["paper_data_current_at_inspection"]["met"])
        self.assertNotIn("paper_data_current_at_inspection",out["unmet_research_targets"])
        self.assertFalse(out["trade_authorized"])

    def test_confirmed_maintenance_window_is_not_an_overdue_tradable_candle(self):
        h,g,f=fixtures(n=250,trades=31,funding_hours=25)
        h["expected_candle"]["status"]="VENUE_CLOSED_SCHEDULED"
        out=research_maturity(h,g,f)
        self.assertTrue(out["checks"]["paper_data_current_at_inspection"]["met"])
        self.assertFalse(out["trade_authorized"])

    def test_missing_data_is_a_blocker(self):
        h,g,f=fixtures(n=250,trades=31,funding_hours=25)
        h["expected_candle"]["status"]="CANDLE_BEHIND"
        h["shadow"]["missed_15m_observation_periods"]=2
        h["shadow"]["latest_contiguous_observed_15m_candles"]=1
        result=research_maturity(h,g,f)
        self.assertIn("paper_data_current_at_inspection",result["unmet_research_targets"])
        self.assertIn("recent_contiguous_observation_streak",result["unmet_research_targets"])
        self.assertEqual(result["historic_missing_15m_observation_periods"],2)

    def test_historic_gaps_do_not_permanently_fail_clean_recent_streak(self):
        h,g,f=fixtures(n=250,trades=31,funding_hours=25)
        h["shadow"]["missed_15m_observation_periods"]=2
        h["shadow"]["latest_contiguous_observed_15m_candles"]=12
        result=research_maturity(h,g,f)
        self.assertEqual(result["historic_missing_15m_observation_periods"],2)
        self.assertTrue(result["checks"]["recent_contiguous_observation_streak"]["met"])
        self.assertFalse(result["trade_authorized"])

    def test_recent_streak_unknown_fails_closed(self):
        h,g,f=fixtures(n=250,trades=31,funding_hours=25)
        del h["shadow"]["latest_contiguous_observed_15m_candles"]
        result=research_maturity(h,g,f)
        self.assertIn("recent_contiguous_observation_streak",
                      result["unmet_research_targets"])

    def test_historic_high_sample_cannot_substitute_for_current_code_evidence(self):
        h,g,f=fixtures(n=250,trades=31,funding_hours=25)
        g["current_source_observed_decisions"]=3
        g["current_source_observed_actions"]={"FLAT":3,"WATCH_LONG":0,"WATCH_SHORT":0}
        g["latest_contiguous_current_source_decisions"]=3
        result=research_maturity(h,g,f)
        self.assertEqual(result["status"],"INSUFFICIENT_FORWARD_EVIDENCE")
        self.assertIn("enough_current_code_source_observed_decisions",
                      result["unmet_research_targets"])
        self.assertIn("recent_current_code_source_contiguous_streak",
                      result["unmet_research_targets"])
        self.assertFalse(result["trade_authorized"])

    def test_unknown_current_source_blocks_readiness(self):
        h,g,f=fixtures(n=250,trades=31,funding_hours=25)
        del g["current_source_observed_decisions"]
        del g["latest_contiguous_current_source_decisions"]
        del g["current_source_observed_actions"]
        result=research_maturity(h,g,f)
        self.assertIn("enough_current_code_source_observed_decisions",
                      result["unmet_research_targets"])
        self.assertFalse(result["trade_authorized"])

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

    def test_legacy_trades_cannot_satisfy_current_model_trade_sample(self):
        h,g,f=fixtures(n=250,trades=31,funding_hours=25)
        g["current_source_closed_paper_trades"]=0
        out=research_maturity(h,g,f)
        self.assertIn("enough_current_source_closed_paper_trades",
                      out["unmet_research_targets"])
        self.assertEqual(out["status"],"INSUFFICIENT_FORWARD_EVIDENCE")
        self.assertFalse(out["trade_authorized"])

    def test_current_source_trades_cannot_exceed_all_completed_trades(self):
        h,g,f=fixtures(n=250,trades=31,funding_hours=25)
        g["current_source_closed_paper_trades"]=32
        with self.assertRaisesRegex(ValueError,"reconcile"):
            research_maturity(h,g,f)

    def test_tampered_current_source_evidence_cannot_inflate_research_targets(self):
        h,g,f=fixtures(n=250,trades=31,funding_hours=25)
        g["current_source_observed_decisions"]=251
        with self.assertRaisesRegex(ValueError,"reconcile"):
            research_maturity(h,g,f)

    def test_current_source_actions_must_reconcile_to_source_count(self):
        h,g,f=fixtures(n=250,trades=31,funding_hours=25)
        g["current_source_observed_actions"]["FLAT"]=249
        with self.assertRaisesRegex(ValueError,"reconcile"):
            research_maturity(h,g,f)

    def test_current_source_streak_cannot_exceed_source_total(self):
        h,g,f=fixtures(n=250,trades=31,funding_hours=25)
        g["latest_contiguous_current_source_decisions"]=251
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
