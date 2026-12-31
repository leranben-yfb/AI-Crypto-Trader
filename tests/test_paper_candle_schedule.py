import unittest
from datetime import datetime, timezone
from paper_candle_schedule import candle_schedule


def at(seconds):
    return datetime.fromtimestamp(seconds, timezone.utc)


class CandleScheduleTests(unittest.TestCase):
    def test_up_to_date_before_next_candle_close(self):
        # 18:14:20 UTC - 18:00 is the most recent completed UTC slot.
        now=18*3600+14*60+20
        latest=18*3600
        out=candle_schedule(latest,now=at(now))
        self.assertEqual(out["status"],"UP_TO_DATE")
        self.assertEqual(out["candles_behind_expected_boundary"],0)

    def test_grace_just_after_new_close(self):
        now=18*3600+15*60+45
        out=candle_schedule(18*3600,now=at(now))
        self.assertEqual(out["status"],"CLOSE_WITHIN_GRACE")
        self.assertEqual(out["candles_behind_expected_boundary"],1)

    def test_unprocessed_close_after_grace(self):
        now=18*3600+18*60
        out=candle_schedule(18*3600,now=at(now))
        self.assertEqual(out["status"],"CANDLE_BEHIND")
        self.assertEqual(out["candles_behind_expected_boundary"],1)

    def test_multiple_missed_slots_not_hidden_by_grace(self):
        now=18*3600+30*60+10
        out=candle_schedule(18*3600,now=at(now))
        self.assertEqual(out["status"],"CANDLE_BEHIND")
        self.assertEqual(out["candles_behind_expected_boundary"],2)

    def test_no_ledger_does_not_claim_health(self):
        self.assertEqual(candle_schedule(None,now=at(18*3600))["status"],"NOT_STARTED")

    def test_future_or_unaligned_watermark_rejected(self):
        with self.assertRaisesRegex(ValueError,"ahead"):
            candle_schedule(18*3600+900,now=at(18*3600))
        with self.assertRaisesRegex(ValueError,"align"):
            candle_schedule(18*3600+1,now=at(18*3600+60))

    def test_confirmed_new_year_maintenance_has_no_fake_15m_bars(self):
        old=int(datetime(2026,12,31,22,0,tzinfo=timezone.utc).timestamp())
        clock=datetime(2026,12,31,22,40,tzinfo=timezone.utc)
        out=candle_schedule(old,now=clock)
        self.assertEqual(out["status"],"VENUE_CLOSED_SCHEDULED")
        self.assertEqual(out["candles_behind_expected_boundary"],0)
        self.assertEqual(out["expected_15m_close_utc"],
                         datetime.fromtimestamp(old,timezone.utc).isoformat())

    def test_immediately_after_reopen_no_nontradable_candle_expected(self):
        last=int(datetime(2026,12,31,22,0,tzinfo=timezone.utc).timestamp())
        now=datetime(2026,12,31,23,5,tzinfo=timezone.utc)
        out=candle_schedule(last,now=now)
        self.assertEqual(out["status"],"UP_TO_DATE")
        self.assertEqual(out["candles_behind_expected_boundary"],0)

    def test_first_reopened_real_candle_is_expected_at_2315(self):
        last=int(datetime(2026,12,31,22,0,tzinfo=timezone.utc).timestamp())
        now=datetime(2026,12,31,23,20,tzinfo=timezone.utc)
        out=candle_schedule(last,now=now)
        self.assertEqual(out["status"],"CANDLE_BEHIND")
        self.assertEqual(out["candles_behind_expected_boundary"],1)

    def test_schedule_does_not_hide_preclosure_staleness(self):
        last=int(datetime(2026,12,31,21,30,tzinfo=timezone.utc).timestamp())
        out=candle_schedule(last,now=datetime(2026,12,31,22,40,tzinfo=timezone.utc))
        self.assertEqual(out["status"],"CANDLE_BEHIND")
        self.assertEqual(out["candles_behind_expected_boundary"],2)

    def test_bad_grace_rejected(self):
        with self.assertRaises(ValueError):
            candle_schedule(0,now=at(900),grace_seconds=900)


if __name__=="__main__":
    unittest.main()
