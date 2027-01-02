"""Genuine paper ENTRY/EXIT attribution must never mix source model eras."""
import json
import tempfile
import unittest
from contextlib import closing
from decimal import Decimal
from pathlib import Path

from crypto_market import Bar
from forward_trade_source_eras import audit_forward_trade_source_eras
from paper_simulator import PaperOrder
from persistent_paper import PaperLedger
from research_fingerprint import research_source_fingerprint
from research_signals import MODEL


def bar(t,o=100,h=103,l=96,c=101):
    return Bar(t,Decimal(str(o)),Decimal(str(h)),Decimal(str(l)),
               Decimal(str(c)),Decimal("100"))


class ForwardTradeEraTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.root=Path(self.tmp.name)
        self.ledger=self.root/"paper.sqlite"
        self.journal=self.root/"shadow.json"

    def tearDown(self):
        self.tmp.cleanup()

    def record_signal(self, *, source=None, action="WATCH_LONG", model=MODEL,
                      include=True, observed="1970-01-01T00:15:01+00:00"):
        rows=[]
        if include:
            entry={"bar_close_unix":900,
                   "bar_close_utc":"1970-01-01T00:15:00+00:00",
                   "research_only":True,
                   "action":action,
                   "model":model,
                   "observed_utc":observed,
                   "reasons":["test candidate"]}
            if source is not None:
                entry["research_source_sha256"]=source
            rows.append(entry)
        self.journal.write_text(json.dumps({"schema":1,"entries":rows}),encoding="utf-8")

    def complete_paper_trade(self):
        with PaperLedger(self.ledger,fee_rate="0",slippage_bps="0") as paper:
            paper.enqueue_observed(
                PaperOrder("LONG",1,Decimal("90"),Decimal("110")),
                signal_close=900,observed_ts=901,signal_id=f"{MODEL}:900")
            paper.advance(bar(900))
            paper.advance(bar(1800))
            paper.advance(bar(2700,o=100,h=112,l=99,c=111))

    def test_current_source_genuine_closed_trade_is_attributed(self):
        self.record_signal(source=research_source_fingerprint())
        self.complete_paper_trade()
        r=audit_forward_trade_source_eras(self.ledger,self.journal)
        self.assertEqual(r["total_completed_paper_trades"],1)
        self.assertEqual(r["current_source_closed_paper_trades"],1)
        self.assertEqual(r["historic_unknown_source_closed_paper_trades"],0)
        self.assertGreater(Decimal(r["current_source_closed_net_pnl_usd"]),Decimal(0))
        self.assertFalse(r["trade_authorized"])

    def test_legacy_without_fingerprint_remains_unknown(self):
        self.record_signal()
        self.complete_paper_trade()
        r=audit_forward_trade_source_eras(self.ledger,self.journal)
        self.assertEqual(r["current_source_closed_paper_trades"],0)
        self.assertEqual(r["historic_unknown_source_closed_paper_trades"],1)

    def test_previous_source_cannot_count_as_current(self):
        current=research_source_fingerprint()
        old=("0"*64 if current!="0"*64 else "1"*64)
        self.record_signal(source=old)
        self.complete_paper_trade()
        r=audit_forward_trade_source_eras(self.ledger,self.journal)
        self.assertEqual(r["current_source_closed_paper_trades"],0)
        self.assertEqual(r["completed_trades_by_source_sha256"][old],1)

    def test_missing_source_cannot_be_forged(self):
        self.record_signal(include=False)
        self.complete_paper_trade()
        r=audit_forward_trade_source_eras(self.ledger,self.journal)
        self.assertEqual(r["current_source_closed_paper_trades"],0)
        self.assertEqual(r["historic_unknown_source_reasons"]["signal_missing_from_shadow_journal"],1)

    def test_observed_action_mismatch_rejected(self):
        self.record_signal(action="FLAT",source=research_source_fingerprint())
        self.complete_paper_trade()
        with self.assertRaisesRegex(ValueError,"contradicts"):
            audit_forward_trade_source_eras(self.ledger,self.journal)

    def test_nonmatching_original_intent_id_remains_unknown(self):
        import sqlite3
        self.record_signal(source=research_source_fingerprint())
        self.complete_paper_trade()
        with closing(sqlite3.connect(self.ledger)) as conn:
            record=conn.execute("SELECT id,payload FROM events WHERE kind='INTENT'").fetchone()
            original=json.loads(record[1])
            original["id"]="different-intent-id"
            conn.execute("UPDATE events SET payload=? WHERE id=?",
                         (json.dumps(original),record[0]))
            conn.commit()
        r=audit_forward_trade_source_eras(self.ledger,self.journal)
        self.assertEqual(r["current_source_closed_paper_trades"],0)
        self.assertEqual(r["historic_unknown_source_closed_paper_trades"],1)

    def test_source_observation_timestamp_mismatch_remains_unknown(self):
        self.record_signal(source=research_source_fingerprint(),
                           observed="1970-01-01T00:15:02+00:00")
        self.complete_paper_trade()
        r=audit_forward_trade_source_eras(self.ledger,self.journal)
        self.assertEqual(r["current_source_closed_paper_trades"],0)
        self.assertEqual(r["historic_unknown_source_reasons"]
                         ["intent_id_or_observation_time_not_matched"],1)

    def test_no_closed_trades_returns_unknown_not_profit(self):
        self.record_signal(include=False)
        with PaperLedger(self.ledger):
            pass
        r=audit_forward_trade_source_eras(self.ledger,self.journal)
        self.assertEqual(r["status"],"NO_COMPLETED_PAPER_TRADES")
        self.assertEqual(r["current_source_closed_paper_trades"],0)
        self.assertFalse(r["trade_authorized"])

    def test_missing_ledger_is_not_created(self):
        r=audit_forward_trade_source_eras(self.ledger,self.journal)
        self.assertEqual(r["status"],"NO_LEDGER")
        self.assertFalse(self.ledger.exists())

    def test_no_broker_api_or_mutable_ledger_client(self):
        import forward_trade_source_eras
        self.assertFalse(hasattr(forward_trade_source_eras,"RESTClient"))
        self.assertFalse(hasattr(forward_trade_source_eras,"PaperLedger"))
        self.assertFalse(hasattr(forward_trade_source_eras,"create_order"))


if __name__=="__main__":
    unittest.main()
