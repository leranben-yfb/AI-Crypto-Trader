"""Continuous position/P&L across BTC research time split; no fake OOS claim."""
import unittest
from datetime import datetime, timezone
from decimal import Decimal
from unittest.mock import patch

from crypto_market import BAR_SECONDS
from temporal_performance import chronological_performance

END = 200 * 86400


def history(days=2):
    frames = {}
    sizes = {"15m":500,"1h":350,"4h":200,"1d":120}
    for tf, step in BAR_SECONDS.items():
        count = sizes[tf]
        frames[tf] = []
        for k in range(count):
            start = END - (count-k)*step
            price = 50000 + k
            frames[tf].append({"start":str(start),"open":str(price),
                               "high":str(price+8),"low":str(price-8),
                               "close":str(price+1),"volume":"100"})
    return {"schema":1,"product_id":"BIP-20DEC30-CDE",
            "as_of_utc":datetime.fromtimestamp(END, timezone.utc).isoformat(),
            "research_days":days, "timeframes":frames}


def sample_report(days=2, *, end_override=None):
    size = days * 96
    first_end = END - days*86400 + 900
    curve = []
    for i in range(size):
        equity = Decimal("10010") if i < size//2 else Decimal("10004")
        curve.append({"timestamp": first_end+i*900, "equity_usd":str(equity),
                      "has_position":i < size-1})
    return {"research_days":days,"equity_curve":curve,
            "performance":{"closed_trades":1},
            "simulator":{"equity_usd":end_override or "10004",
                         "has_position":False},
            "journal":[{"type":"ENTRY","time":first_end-900},
                       {"type":"EXIT","time":END-900}]}


class TemporalPerformanceTests(unittest.TestCase):
    def test_replays_historical_model_once_not_two_reset_accounts(self):
        with patch("temporal_performance.run_backtest", return_value=sample_report()) as backtest:
            report=chronological_performance(history(),later_fraction="0.50")
        backtest.assert_called_once()
        self.assertEqual(report["earlier_segment"]["starting_equity_usd"],"10000")
        self.assertEqual(report["later_segment"]["starting_equity_usd"],"10010")
        self.assertEqual(report["later_segment"]["mark_to_market_pnl_usd"],"-6")
        self.assertEqual(report["whole_replay"]["mark_to_market_pnl_usd"],"4")
        self.assertEqual(report["later_segment"]["closed_paper_trades"],1)
        self.assertFalse(report["trade_authorized"])

    def test_end_equity_cannot_disagree_with_curve(self):
        with patch("temporal_performance.run_backtest",return_value=sample_report(end_override="10005")):
            with self.assertRaisesRegex(ValueError,"reconciliation"):
                chronological_performance(history())

    def test_real_history_replay_reconciles_with_both_segments(self):
        report=chronological_performance(history())
        a=Decimal(report["earlier_segment"]["mark_to_market_pnl_usd"])
        b=Decimal(report["later_segment"]["mark_to_market_pnl_usd"])
        self.assertEqual(a+b,Decimal(report["whole_replay"]["mark_to_market_pnl_usd"]))
        self.assertEqual(report["earlier_segment"]["closed_15m_bars"]+
                         report["later_segment"]["closed_15m_bars"],192)

    def test_candle_gap_in_source_refused(self):
        damaged=history()
        del damaged["timeframes"]["15m"][-20]
        with self.assertRaisesRegex(ValueError,"Missing 15m candle"):
            chronological_performance(damaged)

    def test_future_higher_timeframe_excluded(self):
        original=chronological_performance(history())
        changed=history()
        changed["timeframes"]["4h"].append({
            "start":str(END),"open":"900000","high":"900000",
            "low":"900000","close":"900000","volume":"100"})
        self.assertEqual(chronological_performance(changed),original)

    def test_fraction_and_account_invalid_rejected(self):
        for fraction in ("0.01","0.95","NaN","infinity"):
            with self.subTest(fraction=fraction),self.assertRaises(ValueError):
                chronological_performance(history(),later_fraction=fraction)
        for equity in ("0","-1","NaN"):
            with self.subTest(equity=equity),self.assertRaises(ValueError):
                chronological_performance(history(),starting_equity=equity)

    def test_no_coinbase_order_or_paper_ledger_in_module(self):
        import temporal_performance
        self.assertFalse(hasattr(temporal_performance,"RESTClient"))
        self.assertFalse(hasattr(temporal_performance,"PaperLedger"))
        self.assertFalse(hasattr(temporal_performance,"create_order"))


if __name__=="__main__":
    unittest.main()
