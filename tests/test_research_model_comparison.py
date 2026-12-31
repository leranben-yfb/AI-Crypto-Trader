"""Historical challenger remains separate from the deployed fixed model."""
import unittest
from unittest.mock import patch

from research_model_comparison import compare_fixed_models
from research_pullback import evaluate_pullback


def backtest(_history,*,research_evaluator=None,**kwargs):
    model=("strict" if research_evaluator is None else "pullback")
    return {
        "mode":"OFFLINE_PAPER_BACKTEST",
        "trade_authorized":False,
        "research_model_ids":[model],
        "decisions":{"FLAT":5,"WATCH_LONG":0,"WATCH_SHORT":0},
        "performance":{"closed_trades":0,"closed_trade_net_pnl_usd":"0",
                       "total_fees_usd":"0"},
        "simulator":{"equity_usd":"10000","has_position":False,"pending":False}
    }


def temporal(_history,*,research_evaluator=None,**kwargs):
    return {
        "earlier_segment":{"mark_to_market_pnl_usd":"0"},
        "later_segment":{"mark_to_market_pnl_usd":"0",
                         "closed_paper_trades":0,
                         "open_position_at_end":False}
    }


class ResearchModelComparisonTests(unittest.TestCase):
    def test_strict_model_and_challenger_replayed_under_same_costs(self):
        with patch("research_model_comparison.run_backtest",
                   side_effect=backtest) as runs, \
             patch("research_model_comparison.chronological_performance",
                   side_effect=temporal) as split:
            result=compare_fixed_models({})
        self.assertEqual(runs.call_count,4)
        self.assertEqual(split.call_count,2)
        self.assertEqual(len(result["studies"]),2)
        self.assertIsNone(result["automatically_selected_model"])
        self.assertFalse(result["trade_authorized"])
        self.assertIsNone(runs.call_args_list[1].kwargs["research_evaluator"])
        self.assertIs(runs.call_args_list[2].kwargs["research_evaluator"],
                      evaluate_pullback)

    def test_original_model_cannot_be_granted_live_authority(self):
        def unsafe(_history,**kwargs):
            return {"trade_authorized":True}
        with patch("research_model_comparison.run_backtest",side_effect=unsafe):
            with self.assertRaisesRegex(ValueError,"granted trading"):
                compare_fixed_models({})

    def test_no_trading_adapter_or_broker_calls(self):
        import research_model_comparison
        self.assertFalse(hasattr(research_model_comparison,"RESTClient"))
        self.assertFalse(hasattr(research_model_comparison,"create_order"))
        self.assertFalse(hasattr(research_model_comparison,"PaperLedger"))


if __name__=="__main__":
    unittest.main()
