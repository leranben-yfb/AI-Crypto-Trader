"""Real OHLC indicator continuation across specifically verified closed venue hours."""
import unittest
from datetime import datetime,timezone
from decimal import Decimal

from crypto_market import Bar,latest_contiguous_bars,quality
from venue_calendar import confirms_missing_trading_bars

def ts(day,hour,minute=0):
    return int(datetime(2026,12,day,hour,minute,tzinfo=timezone.utc).timestamp())

def bars_for_15m():
    first=ts(31,6,45)
    source=[first+900*i for i in range(61)]  # ends 21:45
    return [Bar(i,Decimal("50000"),Decimal("50100"),
                Decimal("49900"),Decimal("50050"),Decimal("50"))
            for i in source]+[
            Bar(ts(31,23),Decimal("50010"),Decimal("50100"),
                Decimal("49900"),Decimal("50025"),Decimal("20"))]

class ClosedSessionIndicatorTests(unittest.TestCase):
    def test_holiday_break_preserves_actual_observed_bar_count(self):
        b=bars_for_15m()
        self.assertEqual(len(latest_contiguous_bars(b,900)),1)
        retained=latest_contiguous_bars(b,900,allow_verified_closure=True)
        self.assertEqual(len(retained),len(b))
        self.assertNotIn(ts(31,22),[x.start for x in retained])
        q=quality(b,900,now=ts(31,23,20),min_count=51,
                  allow_verified_closure=True)
        self.assertTrue(q["ok"])
        self.assertEqual(q["missing_bars"],4)
        self.assertTrue(q["history_has_gaps"])
        self.assertEqual(q["latest_contiguous_count"],len(b))

    def test_hourly_approved_absent_bar_can_be_crossed(self):
        self.assertTrue(confirms_missing_trading_bars(ts(31,21),ts(31,23),3600))
        self.assertTrue(confirms_missing_trading_bars(ts(31,21,45),ts(31,23),900))
        self.assertFalse(confirms_missing_trading_bars(ts(31,20),ts(31,0)+86400,14400))

    def test_missing_tradable_candle_still_fails_quality(self):
        b=bars_for_15m()
        b[-1]=Bar(ts(31,23,15),Decimal("50000"),Decimal("50100"),
                  Decimal("49900"),Decimal("50000"),Decimal("10"))
        self.assertEqual(len(latest_contiguous_bars(b,900,allow_verified_closure=True)),1)
        q=quality(b,900,now=ts(31,23,35),min_count=51,
                  allow_verified_closure=True)
        self.assertFalse(q["ok"])

    def test_no_assumed_recurring_monday_maintenance(self):
        before=ts(30,21,45)
        after=ts(30,23)
        self.assertFalse(confirms_missing_trading_bars(before,after,900))

if __name__=="__main__":
    unittest.main()
