"""Predeclared pullback reclaim is never a live Coinbase order signal."""
import unittest
from decimal import Decimal

from research_pullback import MODEL, evaluate_pullback


def market(*, trend="BULL", hourly=None, tactical="MIXED",
           close="102", sma20="100", sma50="105", daily="MIXED",
           momentum="1.2"):
    one_hour = hourly or trend
    frames = {}
    for name, state in (("15m",tactical),("1h",one_hour),
                        ("4h",trend),("1d",daily)):
        metrics={"status":"OK","trend":state}
        if name=="15m":
            metrics.update({"close":close,"sma20":sma20,"sma50":sma50})
        if name=="1h":
            metrics.update({"atr14":"1","momentum20_pct":momentum})
        frames[name]={"quality":{"ok":True},"metrics":metrics}
    return {"mode":"READ_ONLY_RESEARCH","data_usable_for_research":True,
            "timeframes":frames}


class PullbackHypothesisTests(unittest.TestCase):
    def test_bullish_mixed_reclaim_is_watch_long_research_only(self):
        out=evaluate_pullback(market())
        self.assertEqual(out["action"],"WATCH_LONG")
        self.assertEqual(out["model"],MODEL)
        self.assertIs(out["trade_authorized"],False)
        self.assertEqual(Decimal(out["hypothetical_stop"]),Decimal("100.5"))
        self.assertEqual(Decimal(out["hypothetical_target"]),Decimal("105.0"))

    def test_bearish_reclaim_is_watch_short(self):
        out=evaluate_pullback(market(
            trend="BEAR",close="98",sma20="100",sma50="95",momentum="-1.2"))
        self.assertEqual(out["action"],"WATCH_SHORT")
        self.assertIs(out["trade_authorized"],False)
        self.assertEqual(Decimal(out["hypothetical_stop"]),Decimal("99.5"))
        self.assertEqual(Decimal(out["hypothetical_target"]),Decimal("95.0"))

    def test_disagreeing_one_hour_blocks_pullback(self):
        out=evaluate_pullback(market(hourly="MIXED"))
        self.assertEqual(out["action"],"FLAT")
        self.assertIn("does not confirm",out["reasons"][0])

    def test_15min_bear_is_not_a_recovery_entry(self):
        out=evaluate_pullback(market(tactical="BEAR"))
        self.assertEqual(out["action"],"FLAT")

    def test_no_sma_reclaim_is_flat(self):
        out=evaluate_pullback(market(close="99"))
        self.assertEqual(out["action"],"FLAT")
        self.assertIn("not reclaimed",out["reasons"][0])

    def test_daily_opposition_and_unsafe_data_fail_closed(self):
        self.assertEqual(evaluate_pullback(market(daily="BEAR"))["action"],"FLAT")
        damaged=market()
        damaged["data_usable_for_research"]=False
        self.assertEqual(evaluate_pullback(damaged)["action"],"FLAT")

    def test_nonfinite_values_fail_closed(self):
        self.assertEqual(evaluate_pullback(market(momentum="NaN"))["action"],"FLAT")
        self.assertEqual(evaluate_pullback(market(close="inf"))["action"],"FLAT")

    def test_never_has_broker_adapter(self):
        import research_pullback
        self.assertFalse(hasattr(research_pullback,"RESTClient"))
        self.assertFalse(hasattr(research_pullback,"create_order"))
        self.assertFalse(hasattr(research_pullback,"PaperLedger"))


if __name__=="__main__":
    unittest.main()
