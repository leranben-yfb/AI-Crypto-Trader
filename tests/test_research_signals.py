import copy
import unittest
from research_signals import evaluate


def snapshot(trend="BULL", daily="MIXED"):
    frames = {}
    for tf in ("15m", "1h", "4h", "1d"):
        frames[tf] = {"quality": {"ok": True},
                      "metrics": {"status": "OK", "trend": daily if tf == "1d" else trend,
                                  "close": 50000, "atr14": 400,
                                  "momentum20_pct": 2 if trend == "BULL" else -2}}
    return {"mode": "READ_ONLY_RESEARCH", "data_usable_for_research": True,
            "timeframes": frames}


class ResearchSignalTests(unittest.TestCase):
    def test_aligned_bull_is_watch_only(self):
        proposal = evaluate(snapshot())
        self.assertEqual(proposal["action"], "WATCH_LONG")
        self.assertFalse(proposal["trade_authorized"])
        self.assertEqual(proposal["hypothetical_stop"], "49400.0")
        self.assertEqual(proposal["hypothetical_target"], "51200.0")

    def test_aligned_bear_is_watch_only(self):
        p = evaluate(snapshot("BEAR"))
        self.assertEqual(p["action"], "WATCH_SHORT")
        self.assertEqual(p["hypothetical_stop"], "50600.0")

    def test_rejects_opposed_daily(self):
        self.assertEqual(evaluate(snapshot("BULL", "BEAR"))["action"], "FLAT")

    def test_rejects_mixed_four_hour(self):
        s = snapshot()
        s["timeframes"]["4h"]["metrics"]["trend"] = "MIXED"
        self.assertEqual(evaluate(s)["action"], "FLAT")

    def test_rejects_short_term_conflict(self):
        s = snapshot()
        s["timeframes"]["15m"]["metrics"]["trend"] = "BEAR"
        self.assertEqual(evaluate(s)["action"], "FLAT")

    def test_rejects_stale(self):
        s = snapshot()
        s["data_usable_for_research"] = False
        self.assertEqual(evaluate(s)["action"], "FLAT")

    def test_rejects_momentum_conflict(self):
        s = snapshot()
        s["timeframes"]["1h"]["metrics"]["momentum20_pct"] = -1
        self.assertEqual(evaluate(s)["action"], "FLAT")

    def test_rejects_volatility_extremes(self):
        for atr in (10, 3000):
            s = snapshot()
            s["timeframes"]["1h"]["metrics"]["atr14"] = atr
            self.assertEqual(evaluate(s)["action"], "FLAT")

    def test_rejects_invalid(self):
        s = snapshot()
        s["timeframes"]["1h"]["metrics"]["atr14"] = "NaN"
        self.assertEqual(evaluate(s)["action"], "FLAT")

    def test_sizing_rejects_small_equity(self):
        p = evaluate(snapshot(), equity="100")
        self.assertEqual(p["action"], "FLAT")
        self.assertEqual(p["research_contract_sizing"]["contracts"], 0)

    def test_never_grants_trade_authority(self):
        for style in ("BULL", "BEAR"):
            self.assertFalse(evaluate(snapshot(style), equity="10000")["trade_authorized"])


if __name__ == "__main__":
    unittest.main()
