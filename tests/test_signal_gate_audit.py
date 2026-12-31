"""Only genuine observed research decisions may enter signal diagnostics."""
import json
import tempfile
import unittest
from pathlib import Path

from signal_gate_audit import summarize_signal_gates


def decision(close,action="FLAT",reason="4-hour trend is mixed",trends=None):
    result={"bar_close_unix":close,"bar_close_utc":"2026-12-31T18:00:00+00:00",
            "research_only":True,"action":action,"reasons":[reason]}
    if trends is not None:
        result["observed_trends"]=trends
    return result


TRENDS={"15m":"BEAR","1h":"MIXED","4h":"BULL","1d":"MIXED"}


class SignalGateAuditTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.path=Path(self.tmp.name)/"shadow.json"

    def tearDown(self):
        self.tmp.cleanup()

    def write(self,rows):
        self.path.write_text(json.dumps({"schema":1,"entries":rows}),encoding="utf-8")

    def test_empty_journal_reports_zero_not_watch(self):
        r=summarize_signal_gates(self.path)
        self.assertEqual(r["total_observed_decisions"],0)
        self.assertEqual(r["actions"]["FLAT"],0)
        self.assertIsNone(r["latest_observation"])

    def test_real_flat_blockers_and_trend_counts(self):
        self.write([decision(1800,trends=TRENDS),
                    decision(2700,reason="1-hour and 15-minute trends do not confirm 4-hour direction",trends=TRENDS)])
        r=summarize_signal_gates(self.path)
        self.assertEqual(r["actions"]["FLAT"],2)
        self.assertEqual(r["complete_trend_diagnostic_records"],2)
        self.assertEqual(r["timeframe_trend_counts"]["4h"]["BULL"],2)
        self.assertEqual(len(r["flat_reason_counts"]),2)

    def test_source_version_eras_separate_and_legacy_unknown(self):
        first = decision(1800)
        first["research_source_sha256"] = "a" * 64
        next_one = decision(2700)
        next_one["research_source_sha256"] = "b" * 64
        old = decision(3600)
        self.write([first, next_one, old])
        report = summarize_signal_gates(self.path)
        self.assertEqual(report["research_code_eras_observed"], 2)
        self.assertEqual(report["legacy_without_source_fingerprint"], 1)

    def test_current_source_counts_do_not_mix_prior_research_versions(self):
        from research_fingerprint import research_source_fingerprint
        active=research_source_fingerprint()
        different=("0"*64 if active!="0"*64 else "1"*64)
        older=decision(1800)
        older["research_source_sha256"]=different
        current_first=decision(2700)
        current_first["research_source_sha256"]=active
        current_second=decision(3600)
        current_second["research_source_sha256"]=active
        self.write([older,current_first,current_second])
        report=summarize_signal_gates(self.path)
        self.assertEqual(report["total_observed_decisions"],3)
        self.assertEqual(report["current_source_observed_decisions"],2)
        self.assertEqual(report["latest_contiguous_current_source_decisions"],2)
        self.assertEqual(report["research_code_eras_observed"],2)

    def test_missing_current_source_interval_resets_streak_without_forging_entry(self):
        from research_fingerprint import research_source_fingerprint
        active=research_source_fingerprint()
        rows=[decision(1800),decision(2700),decision(5400)]
        for row in rows:
            row["research_source_sha256"]=active
        self.write(rows)
        report=summarize_signal_gates(self.path)
        self.assertEqual(report["current_source_observed_decisions"],3)
        self.assertEqual(report["latest_contiguous_current_source_decisions"],1)

    def test_legacy_at_end_interrupts_current_source_streak(self):
        from research_fingerprint import research_source_fingerprint
        first=decision(1800)
        first["research_source_sha256"]=research_source_fingerprint()
        self.write([first,decision(2700)])
        report=summarize_signal_gates(self.path)
        self.assertEqual(report["current_source_observed_decisions"],1)
        self.assertEqual(report["latest_contiguous_current_source_decisions"],0)
        self.assertEqual(report["legacy_without_source_fingerprint"],1)

    def test_invalid_source_fingerprint_rejected(self):
        item = decision(1800)
        item["research_source_sha256"] = "not-a-sha256"
        self.write([item])
        with self.assertRaisesRegex(ValueError, "fingerprint"):
            summarize_signal_gates(self.path)

    def test_legacy_missing_trends_marked_unknown(self):
        self.write([decision(1800)])
        r=summarize_signal_gates(self.path)
        self.assertEqual(r["legacy_without_trend_diagnostics"],1)
        self.assertEqual(r["complete_trend_diagnostic_records"],0)

    def test_watch_is_not_counted_as_flat_blocker(self):
        self.write([decision(1800,action="WATCH_LONG",reason="hypothetical")])
        r=summarize_signal_gates(self.path)
        self.assertEqual(r["actions"]["WATCH_LONG"],1)
        self.assertEqual(r["flat_reason_counts"],{})

    def test_unsafe_nonresearch_row_rejected(self):
        row=decision(1800)
        row["research_only"]=False
        self.write([row])
        with self.assertRaises(ValueError):
            summarize_signal_gates(self.path)

    def test_invalid_trend_data_rejected(self):
        self.write([decision(1800,trends={"15m":"BULL"})])
        with self.assertRaisesRegex(ValueError,"Malformed"):
            summarize_signal_gates(self.path)

    def test_duplicate_reason_within_one_event_only_counted_once(self):
        row=decision(1800)
        row["reasons"]=["mixed","mixed"]
        self.write([row])
        self.assertEqual(summarize_signal_gates(self.path)["flat_reason_counts"]["mixed"],1)


if __name__=="__main__":
    unittest.main()
