"""Only saved forward model observations count as trend confirmation evidence."""
import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from observed_trend_gate_diagnostic import summarize_observed_alignment
from research_fingerprint import research_source_fingerprint


def row(t,*,main="BULL",hourly="MIXED",tactical="BEAR",daily="MIXED",action="FLAT",source=True):
    result={
        "bar_close_unix":t,
        "bar_close_utc":datetime.fromtimestamp(t,timezone.utc).isoformat(),
        "observed_utc":datetime.fromtimestamp(t+5,timezone.utc).isoformat(),
        "research_only":True,
        "action":action,
        "reasons":["actual recorded decision"],
        "observed_trends":{"15m":tactical,"1h":hourly,"4h":main,"1d":daily}
    }
    if source:
        result["research_source_sha256"]=research_source_fingerprint()
    return result


class ObservedAlignmentTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.file=Path(self.tmp.name)/"signals.json"

    def tearDown(self):
        self.tmp.cleanup()

    def save(self,rows):
        self.file.write_text(json.dumps({"schema":1,"entries":rows}),encoding="utf-8")

    def test_empty_journal_zero_no_fabricated_signals(self):
        r=summarize_observed_alignment(self.file)
        self.assertEqual(r["current_code"]["total_recorded_decisions"],0)
        self.assertEqual(r["current_code"]["actual_recorded_watch_signals"],0)
        self.assertFalse(r["trade_authorized"])
        self.assertFalse(self.file.exists())

    def test_actual_4h_bull_1h_mixed_15m_bear_is_neither_confirmed(self):
        self.save([row(900)])
        r=summarize_observed_alignment(self.file)
        self.assertEqual(r["current_code"]["dominant_4h_bull"],1)
        self.assertEqual(r["current_code"]["neither_1h_nor_15m_aligns"],1)
        self.assertEqual(r["current_code"]["exactly_one_of_1h_15m_aligns"],0)
        self.assertEqual(r["current_code"]["actual_recorded_watch_signals"],0)

    def test_exactly_one_confirming_direction_is_not_a_watch(self):
        self.save([row(900,hourly="BULL"),
                   row(1800,hourly="MIXED",tactical="BULL")])
        r=summarize_observed_alignment(self.file)["current_code"]
        self.assertEqual(r["exactly_one_of_1h_15m_aligns"],2)
        self.assertEqual(r["only_1h_confirms_4h"],1)
        self.assertEqual(r["only_15m_confirms_4h"],1)
        self.assertEqual(r["actual_recorded_watch_signals"],0)

    def test_both_confirm_but_daily_opposition_still_flat(self):
        self.save([row(900,hourly="BULL",tactical="BULL",daily="BEAR")])
        r=summarize_observed_alignment(self.file)["current_code"]
        self.assertEqual(r["both_1h_15m_align_with_4h"],1)
        self.assertEqual(r["daily_opposes_4h"],1)
        self.assertEqual(r["trend_stage_aligned_but_flat"],1)
        self.assertEqual(r["actual_recorded_watch_signals"],0)

    def test_4h_mixed_not_incorrectly_counted_as_near_miss(self):
        self.save([row(900,main="MIXED",hourly="MIXED",tactical="MIXED")])
        r=summarize_observed_alignment(self.file)["current_code"]
        self.assertEqual(r["dominant_4h_mixed"],1)
        self.assertEqual(r["both_1h_15m_align_with_4h"],0)
        self.assertEqual(r["neither_1h_nor_15m_aligns"],0)

    def test_source_versions_and_unknown_legacy_not_mixed(self):
        current=row(900)
        previous=row(1800)
        previous["research_source_sha256"]="0"*64
        legacy=row(2700,source=False)
        legacy.pop("observed_trends")
        self.save([current,previous,legacy])
        r=summarize_observed_alignment(self.file)
        self.assertEqual(r["all_time"]["total_recorded_decisions"],3)
        self.assertEqual(r["current_code"]["total_recorded_decisions"],1)
        self.assertEqual(r["all_time"]["unknown_trend_diagnostics"],1)

    def test_invalid_observed_trend_fails_closed(self):
        record=row(900)
        record["observed_trends"]["1h"]="MAGIC"
        self.save([record])
        with self.assertRaisesRegex(ValueError,"trend"):
            summarize_observed_alignment(self.file)

    def test_no_live_exchange_or_mutable_paper_adapter(self):
        import observed_trend_gate_diagnostic as diag
        self.assertFalse(hasattr(diag,"RESTClient"))
        self.assertFalse(hasattr(diag,"PaperLedger"))
        self.assertFalse(hasattr(diag,"create_order"))

if __name__=="__main__":
    unittest.main()
