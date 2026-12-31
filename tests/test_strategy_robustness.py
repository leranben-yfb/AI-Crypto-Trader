"""Test trade accounting/cost stress with no Coinbase or real order activity."""
import unittest
from unittest.mock import patch
from decimal import Decimal

from strategy_robustness import robustness_report
from cost_sensitivity import SCENARIOS
from crypto_market import BAR_SECONDS
from datetime import datetime,timezone


END=200*86400


def history():
    result={}
    for tf,step in BAR_SECONDS.items():
        n={"15m":500,"1h":350,"4h":200,"1d":120}[tf]
        candles=[]
        for index in range(n):
            p=45000+index
            candles.append({"start":str(END-(n-index)*step),
                            "open":str(p),"high":str(p+10),
                            "low":str(p-10),"close":str(p+1),"volume":"100"})
        result[tf]=candles
    return {"schema":1,"product_id":"BIP-20DEC30-CDE",
            "research_days":1,
            "as_of_utc":datetime.fromtimestamp(END,timezone.utc).isoformat(),
            "timeframes":result}


def fake_backtest(*args,**kwargs):
    # Two completed positive trades. The second trade carries most profits.
    trades=[{"round_trip_net_pnl_usd":"3"},{"round_trip_net_pnl_usd":"7"}]
    return {"mode":"OFFLINE_PAPER_BACKTEST",
            "trades":trades,
            "performance":{"closed_trades":2,"closed_trade_net_pnl_usd":"10",
                           "total_fees_usd":"2",
                           "realized_cash_change_usd":"10"},
            "simulator":{"equity_usd":"10010","realized_pnl_usd":"10",
                         "has_position":False,"pending":False}}


class StrategyRobustnessTests(unittest.TestCase):
    def test_real_backtest_all_cost_scenarios(self):
        result=robustness_report(history())
        self.assertEqual(result["mode"],"OFFLINE_BTC_COST_AND_CONCENTRATION_RESEARCH")
        self.assertEqual(len(result["scenarios"]),len(SCENARIOS))
        self.assertEqual([x["name"] for x in result["scenarios"]],[s[0] for s in SCENARIOS])
        self.assertFalse(result["trade_authorized"])
        self.assertEqual(result["research_verdict"],"INSUFFICIENT_COMPLETED_TRADES")

    def test_no_closed_trades_is_unknown_not_zero_best(self):
        fake=fake_backtest()
        fake["trades"]=[]
        fake["performance"]["closed_trades"]=0
        fake["performance"]["closed_trade_net_pnl_usd"]="0"
        fake["performance"]["realized_cash_change_usd"]="0"
        fake["simulator"]["realized_pnl_usd"]="0"
        fake["simulator"]["equity_usd"]="10000"
        with patch("strategy_robustness.run_backtest",return_value=fake):
            result=robustness_report({})
        base=result["scenarios"][1]
        self.assertIsNone(base["best_closed_trade_net_usd"])
        self.assertIsNone(base["largest_winner_share_of_gross_positive_pnl_pct"])
        self.assertEqual(result["research_verdict"],"INSUFFICIENT_COMPLETED_TRADES")

    def test_concentration_diagnostic_without_replaying_subset(self):
        with patch("strategy_robustness.run_backtest",side_effect=fake_backtest) as run:
            result=robustness_report({})
        self.assertEqual(run.call_count,4)
        base=result["scenarios"][1]
        self.assertEqual(Decimal(base["closed_trade_net_excluding_best_arithmetic_usd"]),Decimal(3))
        self.assertEqual(Decimal(base["largest_winner_share_of_gross_positive_pnl_pct"]),Decimal(70))
        self.assertEqual(base["closed_paper_trades"],2)

    def test_open_paper_exposure_is_incomplete_even_if_profitable(self):
        fake=fake_backtest()
        fake["simulator"]["has_position"]=True
        with patch("strategy_robustness.run_backtest",return_value=fake):
            result=robustness_report({})
        self.assertEqual(result["research_verdict"],"INCOMPLETE_OPEN_PAPER_EXPOSURE")

    def test_reconciliation_failure_detected(self):
        fake=fake_backtest()
        fake["performance"]["closed_trade_net_pnl_usd"]="11"
        with patch("strategy_robustness.run_backtest",return_value=fake):
            with self.assertRaisesRegex(ValueError,"reconcile"):
                robustness_report({})

    def test_invalid_starting_equity_rejected(self):
        for value in ("0","-1","NaN","Infinity"):
            with self.subTest(value=value),self.assertRaises(ValueError):
                robustness_report(history(),starting_equity=value)

    def test_rejects_negative_fees(self):
        fake=fake_backtest()
        fake["performance"]["total_fees_usd"]="-2"
        with patch("strategy_robustness.run_backtest",return_value=fake):
            with self.assertRaisesRegex(ValueError,"Negative"):
                robustness_report({})

    def test_venue_and_paper_ledger_not_imported(self):
        import strategy_robustness
        self.assertFalse(hasattr(strategy_robustness,"RESTClient"))
        self.assertFalse(hasattr(strategy_robustness,"PaperLedger"))
        self.assertFalse(hasattr(strategy_robustness,"create_order"))


if __name__=="__main__":
    unittest.main()
