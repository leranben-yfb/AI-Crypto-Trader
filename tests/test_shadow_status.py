import tempfile
import unittest
import json
from pathlib import Path
from datetime import datetime, timezone
from shadow_status import summarize

def row(ts, action, observed=None):
    from datetime import datetime, timezone
    return {"bar_close_unix": ts,
            "bar_close_utc": datetime.fromtimestamp(ts, timezone.utc).isoformat(),
            "action": action, "research_only": True,
            **({"observed_utc": datetime.fromtimestamp(observed,timezone.utc).isoformat()}
               if observed is not None else {})}

class StatusTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.path=Path(self.tmp.name)/"journal.json"

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, rows):
        self.path.write_text(json.dumps({"schema":1,"entries":rows}),encoding="utf-8")

    def test_empty_journal(self):
        r=summarize(self.path)
        self.assertEqual(r["total_observations"],0)
        self.assertIsNone(r["last_observed_utc"])

    def test_missing_periods_are_explicit(self):
        a=1798737300
        self.write([row(a,"FLAT",a+20),row(a+2700,"WATCH_LONG",a+2710)])
        r=summarize(self.path,now=datetime.fromtimestamp(a+3000,timezone.utc))
        self.assertEqual(r["missed_15m_observation_periods"],2)
        self.assertEqual(r["actions"]["WATCH_LONG"],1)
        self.assertEqual(r["seconds_since_last_observation"],290)

    def test_old_gap_is_preserved_while_recent_streak_recovers(self):
        a=1798737300
        self.write([row(a,"FLAT",a+10),
                    row(a+2700,"FLAT",a+2710),
                    row(a+3600,"FLAT",a+3610),
                    row(a+4500,"FLAT",a+4510)])
        r=summarize(self.path,now=datetime.fromtimestamp(a+4600,timezone.utc))
        self.assertEqual(r["missed_15m_observation_periods"],2)
        self.assertEqual(r["latest_contiguous_observed_15m_candles"],3)
        self.assertEqual(r["longest_contiguous_observed_15m_candles"],3)

    def test_new_gap_resets_only_recent_streak(self):
        a=1798737300
        self.write([row(a,"FLAT",a+10),
                    row(a+900,"FLAT",a+910),
                    row(a+3600,"FLAT",a+3610)])
        r=summarize(self.path,now=datetime.fromtimestamp(a+3700,timezone.utc))
        self.assertEqual(r["missed_15m_observation_periods"],2)
        self.assertEqual(r["latest_contiguous_observed_15m_candles"],1)
        self.assertEqual(r["longest_contiguous_observed_15m_candles"],2)

    def test_legacy_observation_never_faked(self):
        a=1798737300
        self.write([row(a,"FLAT")])
        r=summarize(self.path)
        self.assertEqual(r["legacy_without_observed_timestamp"],1)
        self.assertIsNone(r["last_observed_utc"])

    def test_observation_before_close_rejected(self):
        a=1798737300
        self.write([row(a,"FLAT",a-1)])
        with self.assertRaisesRegex(ValueError,"predates"):
            summarize(self.path)

if __name__=="__main__":
    unittest.main()
