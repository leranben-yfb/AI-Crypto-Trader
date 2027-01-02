"""No active BTC position is mutated by prospective adaptive-exit experiments."""
import unittest
from decimal import Decimal

from crypto_market import Bar
from dynamic_exit_shadow import DynamicExitShadow, DynamicExitPolicy

D=Decimal


def bar(t,o=100,h=103,l=97,c=100):
    return Bar(t,D(str(o)),D(str(h)),D(str(l)),D(str(c)),D("1"))


class DynamicShadowRiskTests(unittest.TestCase):
    def short(self, **overrides):
        args=dict(side="SHORT", entry="100", stop="110", target="70",
                  contracts=2,entry_bar_start=900,fee_rate="0",slippage_bps="0")
        args.update(overrides)
        return DynamicExitShadow(**args)

    def long(self, **overrides):
        args=dict(side="LONG",entry="100",stop="90",target="130",
                  contracts=2,entry_bar_start=900,fee_rate="0",slippage_bps="0")
        args.update(overrides)
        return DynamicExitShadow(**args)

    def test_short_break_even_tightens_only_after_favorable_bar_closes(self):
        sim=self.short()
        first=sim.on_bar(bar(900,o=100,h=102,l=89,c=95),atr="4",
                         trend15="BEAR",trend1h="BEAR")
        self.assertEqual(first["old_stop"],"110")
        self.assertEqual(first["new_stop"],"100")
        self.assertEqual(first["effective_from_bar_start"],1800)
        second=sim.on_bar(bar(1800,o=99,h=101,l=96,c=100),atr="4")
        self.assertEqual(second["status"],"SHADOW_EXIT_MODELED")
        self.assertEqual(second["exit"]["reason"],"STOP")
        self.assertEqual(D(second["exit"]["fill_price"]),D("100"))
        self.assertFalse(second["trade_authorized"])

    def test_original_stop_first_even_if_candle_would_trigger_trailing(self):
        sim=self.short()
        # Old stop is hit, so no closing-bar new stop may override it.
        result=sim.on_bar(bar(900,o=100,h=111,l=75,c=80),atr="2")
        self.assertEqual(result["status"],"SHADOW_EXIT_MODELED")
        self.assertEqual(result["exit"]["reason"],"STOP")
        self.assertEqual(result["old_stop"],"110")
        self.assertEqual(sim.snapshot()["current_shadow_stop"],"110")

    def test_ambiguous_stop_target_uses_stop_first(self):
        sim=self.short()
        result=sim.on_bar(bar(900,o=100,h=115,l=65,c=90),atr="2")
        self.assertEqual(result["exit"]["reason"],"STOP")

    def test_gapping_short_stop_uses_worse_open(self):
        sim=self.short()
        result=sim.on_bar(bar(900,o=115,h=117,l=102,c=107),atr="2")
        self.assertEqual(D(result["exit"]["fill_price"]),D("115"))

    def test_atr_trail_never_widens_short_stop(self):
        sim=self.short()
        first=sim.on_bar(bar(900,o=100,h=101,l=83,c=84),atr="3",
                         trend15="BEAR",trend1h="BEAR")
        self.assertEqual(first["new_stop"],"90")
        next_result=sim.on_bar(bar(1800,o=84,h=89,l=82,c=85),atr="10")
        self.assertEqual(next_result["new_stop"],"90")
        self.assertFalse(next_result["stop_tightened"])

    def test_long_dynamic_stop_only_tightens(self):
        sim=self.long()
        first=sim.on_bar(bar(900,o=100,h=116,l=99,c=115),atr="4")
        self.assertEqual(first["new_stop"],"107")
        later=sim.on_bar(bar(1800,o=115,h=116,l=108,c=110),atr="10")
        self.assertEqual(later["new_stop"],"107")

    def test_trend_deterioration_warns_no_fabricated_close(self):
        sim=self.short()
        state=sim.on_bar(bar(900),atr="3",trend15="BULL",trend1h="BULL")
        self.assertEqual(state["risk_warnings"],["15M_OPPOSES_POSITION","1H_OPPOSES_POSITION"])
        self.assertFalse(sim.closed)
        self.assertFalse(state["trade_authorized"])

    def test_unknown_atr_does_not_invent_volatility(self):
        sim=self.short()
        result=sim.on_bar(bar(900,o=100,h=102,l=82,c=84),atr=None)
        self.assertEqual(result["new_stop"],"100")
        self.assertNotIn("AFTER_CLOSE_ATR_TRAIL_RESEARCH",result["reasons"])

    def test_gap_or_repeat_refused_without_state_advancement(self):
        sim=self.short()
        with self.assertRaisesRegex(ValueError,"Missing"):
            sim.on_bar(bar(1800),atr="3")
        self.assertEqual(sim.next_bar_start,900)
        sim.on_bar(bar(900),atr="3")
        with self.assertRaisesRegex(ValueError,"Missing"):
            sim.on_bar(bar(900),atr="3")

    def test_short_profit_target_not_moved_by_policy(self):
        sim=self.short()
        sim.on_bar(bar(900,o=100,h=101,l=85,c=90),atr="5")
        self.assertEqual(sim.snapshot()["original_target"],"70")

    def test_invalid_policy_or_price_fails(self):
        with self.assertRaisesRegex(ValueError,"policy"):
            DynamicExitPolicy(breakeven_after_r=D("2"),atr_trail_after_r=D("1"))
        with self.assertRaisesRegex(ValueError,"geometry"):
            self.short(stop="99")
        with self.assertRaisesRegex(ValueError,"ATR"):
            self.short().on_bar(bar(900),atr="-1")

    def test_no_broker_or_mutable_paper_adapter(self):
        import dynamic_exit_shadow as module
        for name in ("RESTClient","PaperLedger","create_order","update_paper_ledger"):
            self.assertFalse(hasattr(module,name))


if __name__=="__main__":
    unittest.main()
