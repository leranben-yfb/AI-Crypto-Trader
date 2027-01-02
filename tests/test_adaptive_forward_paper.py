"""Prospective adaptive BTC simulated paper ledger, no retroactive P&L or orders."""
import json
import sqlite3
from contextlib import closing
import tempfile
import unittest
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

from adaptive_forward_paper import advance_adaptive_forward
from adaptive_status import inspect_adaptive
from crypto_market import PRODUCT_ID


def bars(first=0,last=19,*,entry_open=None,profit_at=None,stop_at=None):
    records=[]
    for i in range(first,last+1):
        price=100
        low=97
        high=103
        close=100
        if entry_open is not None and i==entry_open:
            low=84
            high=101
            close=90
        if profit_at is not None and i==profit_at:
            low=88
            high=102
            close=90
        if stop_at is not None and i==stop_at:
            high=112
            low=99
            close=108
        records.append({"start":i*900,"open":price,"high":high,"low":low,
                        "close":close,"volume":1})
    return records


def history(rows):
    asof=rows[-1]["start"]+900
    return {"schema":1,"product_id":PRODUCT_ID,
            "as_of_utc":datetime.fromtimestamp(asof,timezone.utc).isoformat(),
            "timeframes":{"15m":rows,"1h":[],"4h":[],"1d":[]}}


def journal(signal_close=20*900,seen=20*900+60):
    return {"schema":1,"entries":[{
        "research_only":True,"bar_close_unix":signal_close,
        "bar_close_utc":datetime.fromtimestamp(signal_close,timezone.utc).isoformat(),
        "observed_utc":datetime.fromtimestamp(seen,timezone.utc).isoformat(),
        "research_source_sha256":"a"*64,"model":"BTC_TREND_CONFIRM_RESEARCH_0.1",
        "action":"WATCH_SHORT",
        "hypothetical_setup":{"reference_price":"100",
                              "hypothetical_stop":"110",
                              "hypothetical_target":"70"},
        "reasons":["actual test observed setup"]
    }]}


class AdaptiveForwardPaperTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.path=Path(self.temp.name)/"adaptive.sqlite"
        self.empty={"schema":1,"entries":[]}

    def tearDown(self):
        self.temp.cleanup()

    def run_cycle(self,rows,signals=None,now=None):
        return advance_adaptive_forward(history(rows),self.empty if signals is None else signals,
            ledger_path=self.path,now_unix=(rows[-1]["start"]+900+60 if now is None else now))

    def raw(self):
        with closing(sqlite3.connect(str(self.path))) as db:
            state=json.loads(db.execute("SELECT state FROM adaptive_account WHERE id=1").fetchone()[0])
            events=[(k,json.loads(p)) for k,p in db.execute(
                "SELECT kind,payload FROM adaptive_events ORDER BY id")]
        return state,events

    def test_new_adaptive_status_reads_without_creating_or_modifying_account(self):
        blank=inspect_adaptive(self.path)
        self.assertEqual(blank["status"],"NOT_ACTIVATED")
        self.assertFalse(self.path.exists())
        self.run_cycle(bars(last=19))
        before=self.raw()
        r=inspect_adaptive(self.path)
        self.assertEqual(r["status"],"FORWARD_ADAPTIVE_RESEARCH_ACTIVE")
        self.assertEqual(r["closed_simulated_trades"],0)
        self.assertFalse(r["open_simulated_position"])
        self.assertFalse(r["trade_authorized"])
        self.assertEqual(self.raw(),before)

    def test_status_shows_future_stop_separately_from_effective_stop(self):
        self.run_cycle(bars(last=19))
        s=journal()
        self.run_cycle(bars(last=20),s)
        self.run_cycle(bars(last=21,entry_open=21),s)
        current=inspect_adaptive(self.path)
        self.assertTrue(current["open_simulated_position"])
        self.assertEqual(current["effective_stop"],"110")
        self.assertIsNotNone(current["future_proposed_stop"])
        self.assertEqual(current["pending_protective_changes"],1)

    def test_first_launch_starts_at_latest_real_closed_candle_no_backfill(self):
        r=self.run_cycle(bars(last=19),journal(signal_close=15*900,seen=15*900+10))
        self.assertEqual(r["status"],"ACTIVATED_FROM_LATEST_REAL_CANDLE")
        self.assertEqual(r["processed_real_15m_bars"],0)
        self.assertEqual(r["closed_trades"],0)
        self.assertFalse(r["trade_authorized"])
        state,events=self.raw()
        self.assertEqual(state["sim"]["last_bar_start"],19*900)
        self.assertEqual([k for k,_ in events],["ACTIVATED"])

    def test_observed_short_enters_later_bar_and_next_bar_only_stop_proposal(self):
        self.run_cycle(bars(last=19))
        # BAR 20 closes, signal is observed shortly after BAR 20 opens,
        # so it cannot fill until BAR 21 opens.
        s=journal()
        r=self.run_cycle(bars(last=20),s)
        self.assertEqual(r["new_simulated_fills"],0)
        r=self.run_cycle(bars(last=21,entry_open=21),s)
        self.assertEqual(r["new_simulated_fills"],1)
        self.assertTrue(r["open_position"])
        self.assertGreaterEqual(r["adjustments"],1)
        state,events=self.raw()
        self.assertEqual(state["sim"]["position"]["side"],"SHORT")
        self.assertEqual(Decimal(state["sim"]["position"]["stop"]),Decimal(110))
        amendments=[p for k,p in events if k=="STOP_PROPOSED"]
        self.assertTrue(amendments)
        # BAR 21 closes at 22*900 and the monitor only observes it at
        # 22*900+60; protection can be active no earlier than BAR 23.
        self.assertEqual(amendments[-1]["effective_no_earlier_than"],23*900)
        self.assertGreater(Decimal(amendments[-1]["proposed_stop"]),Decimal(0))
        r=self.run_cycle(bars(last=22,entry_open=21),s)
        self.assertEqual(r["current_stop"],"110")
        self.assertEqual(r["new_simulated_fills"],0)
        future=bars(last=23,entry_open=21)
        future[-1].update({"open":90,"high":96,"low":85,"close":90})
        r=self.run_cycle(future,s)
        self.assertLess(Decimal(r["current_stop"]),Decimal(110))
        state,events=self.raw()
        self.assertEqual(len([k for k,_ in events if k=="ENTRY"]),1)
        self.assertEqual(len([k for k,_ in events if k=="STOP_EFFECTIVE"]),1)

    def test_restart_deduplicates_same_candle_and_same_entry(self):
        self.run_cycle(bars(last=19))
        s=journal()
        self.run_cycle(bars(last=20),s)
        r=self.run_cycle(bars(last=21,entry_open=21),s)
        state0,events0=self.raw()
        self.assertEqual(r["new_simulated_fills"],1)
        rerun=self.run_cycle(bars(last=21,entry_open=21),s)
        self.assertEqual(rerun["processed_real_15m_bars"],0)
        self.assertEqual(rerun["new_simulated_fills"],0)
        self.assertEqual((state0,events0),self.raw())

    def test_gap_fails_closed_without_partial_account_modification(self):
        self.run_cycle(bars(last=19))
        state0,events0=self.raw()
        missing=bars(last=21)
        missing=[row for row in missing if row["start"]!=20*900]
        with self.assertRaisesRegex(ValueError,"Missing adaptive execution candle"):
            self.run_cycle(missing,journal())
        self.assertEqual((state0,events0),self.raw())

    def test_signal_observed_before_actual_new_cycle_launch_cannot_enter(self):
        # The newest saved closed candle is 19 (ends at bar 20 open),
        # but actual activation occurs minutes LATER than the existing
        # saved signal observation in that same 15m interval.
        self.run_cycle(bars(last=19),now=20*900+300)
        prior=journal(signal_close=20*900,seen=20*900+60)
        r=self.run_cycle(bars(last=21,entry_open=21),prior,now=22*900+60)
        self.assertEqual(r["new_simulated_fills"],0)
        self.assertFalse(r["open_position"])

    def test_pre_activation_trades_never_filled_and_no_synthetic_profit(self):
        self.run_cycle(bars(last=19))
        signal=journal(signal_close=18*900,seen=18*900+10)
        r=self.run_cycle(bars(last=22,entry_open=21),signal)
        self.assertFalse(r["open_position"])
        self.assertEqual(r["new_simulated_fills"],0)
        self.assertEqual(r["paper_equity_usd"],"10000")

    def test_genuine_shadow_stop_can_exit_later_not_previous_candle(self):
        self.run_cycle(bars(last=19))
        signal=journal()
        self.run_cycle(bars(last=20),signal)
        self.run_cycle(bars(last=21,entry_open=21),signal)
        self.run_cycle(bars(last=22,entry_open=21),signal)
        future=bars(last=23,entry_open=21)
        # This bar hits the tightened 100 price-break-even stop but not
        # original 110 stop. It is the FIRST bar allowed to use adjustment.
        future[-1].update({"open":95,"high":105,"low":88,"close":100})
        outcome=self.run_cycle(future,signal)
        self.assertEqual(outcome["closed_trades"],1)
        self.assertFalse(outcome["open_position"])
        _,events=self.raw()
        exits=[e for kind,e in events if kind=="EXIT"]
        self.assertEqual(len(exits),1)
        self.assertEqual(exits[0]["reason"],"STOP")

    def test_adaptive_research_source_change_refuses_silent_policy_migration(self):
        self.run_cycle(bars(last=19))
        with closing(sqlite3.connect(self.path)) as db:
            raw=db.execute("SELECT state FROM adaptive_account WHERE id=1").fetchone()[0]
            state=json.loads(raw)
            state["policy_source_sha256"]="0"*64
            db.execute("UPDATE adaptive_account SET state=? WHERE id=1",
                       (json.dumps(state),))
            db.commit()
        with self.assertRaisesRegex(ValueError,"policy code changed"):
            self.run_cycle(bars(last=20),journal())
        with self.assertRaisesRegex(ValueError,"policy code changed"):
            inspect_adaptive(self.path)

    def test_matched_fixed_control_keeps_original_stop_while_adaptive_exits(self):
        fixed=self.path.with_name("fixed.sqlite")
        signal=journal()
        def control(source):
            return advance_adaptive_forward(history(source),signal,
                ledger_path=fixed,policy_mode="fixed",
                now_unix=source[-1]["start"]+960)
        start=bars(last=19)
        self.run_cycle(start)
        control(start)
        for until in (20,21,22):
            source=bars(last=until,entry_open=21)
            self.run_cycle(source,signal)
            control(source)
        source=bars(last=23,entry_open=21)
        source[-1].update({"open":95,"high":105,"low":88,"close":100})
        adaptive=self.run_cycle(source,signal)
        baseline=control(source)
        self.assertEqual(adaptive["closed_trades"],1)
        self.assertFalse(adaptive["open_position"])
        self.assertEqual(baseline["closed_trades"],0)
        self.assertTrue(baseline["open_position"])
        self.assertEqual(baseline["current_stop"],"110")
        self.assertFalse(adaptive["trade_authorized"])
        self.assertFalse(baseline["trade_authorized"])
        fixed_status=inspect_adaptive(fixed)
        self.assertEqual(fixed_status["status"],"FORWARD_FIXED_CONTROL_ACTIVE")
        self.assertEqual(fixed_status["effective_stop"],"110")

    def test_entry_and_target_exit_in_same_15m_bar_never_crashes(self):
        signal=journal()
        self.run_cycle(bars(last=19))
        self.run_cycle(bars(last=20),signal)
        extreme=bars(last=21)
        extreme[-1].update({"open":100,"high":101,"low":65,"close":70})
        result=self.run_cycle(extreme,signal)
        self.assertEqual(result["new_simulated_fills"],2)
        self.assertEqual(result["closed_trades"],1)
        self.assertFalse(result["open_position"])
        self.assertIsNone(result["current_stop"])
        state,events=self.raw()
        self.assertIsNone(state["active_shadow"])
        self.assertIsNone(state["sim"]["position"])
        self.assertIsNone(state["pending_signal"])
        self.assertEqual([k for k,_ in events].count("ENTRY"),1)
        self.assertEqual([k for k,_ in events].count("EXIT"),1)
        self.assertEqual([e["reason"] for k,e in events if k=="EXIT"],["TARGET"])
        self.assertTrue(Decimal(result["paper_equity_usd"])>Decimal("10000"))
        self.assertEqual(self.run_cycle(extreme,signal)["new_simulated_fills"],0)
        self.assertEqual(self.raw(),(state,events))
        self.assertEqual(inspect_adaptive(self.path)["closed_simulated_trades"],1)

    def test_entry_and_stop_exit_in_same_15m_bar_conservatively_stops(self):
        signal=journal()
        self.run_cycle(bars(last=19))
        self.run_cycle(bars(last=20),signal)
        extreme=bars(last=21)
        extreme[-1].update({"open":100,"high":115,"low":65,"close":90})
        result=self.run_cycle(extreme,signal)
        self.assertEqual(result["new_simulated_fills"],2)
        self.assertEqual(result["closed_trades"],1)
        self.assertFalse(result["open_position"])
        self.assertEqual([e["reason"] for k,e in self.raw()[1] if k=="EXIT"],["STOP"])
        self.assertTrue(Decimal(result["paper_equity_usd"])<Decimal("10000"))

    def test_known_prior_implementation_hash_migrates_once_without_account_reset(self):
        import adaptive_forward_paper as module
        self.run_cycle(bars(last=19))
        with closing(sqlite3.connect(self.path)) as conn:
            payload=json.loads(conn.execute(
                "SELECT state FROM adaptive_account WHERE id=1").fetchone()[0])
            payload["policy_source_sha256"]=module.LEGACY_IMPL_SHA256
            conn.execute("UPDATE adaptive_account SET state=? WHERE id=1",
                         (json.dumps(payload),))
            conn.commit()
        initial_state,initial_events=self.raw()
        self.assertEqual(initial_state["sim"]["cash"],"10000")
        result=self.run_cycle(bars(last=20),journal())
        self.assertEqual(result["new_simulated_fills"],0)
        state,events=self.raw()
        self.assertEqual(state["policy_source_sha256"],module.POLICY_SOURCE_SHA256)
        self.assertEqual([k for k,_ in events].count("POLICY_IMPLEMENTATION_PATCH"),1)
        self.assertEqual(state["sim"]["starting_equity"],initial_state["sim"]["starting_equity"])
        self.assertEqual(state["sim"]["cash"],initial_state["sim"]["cash"])
        self.assertEqual(events[0],initial_events[0])
        self.assertEqual(inspect_adaptive(self.path)["known_implementation_patches"],1)
        self.run_cycle(bars(last=20),journal())
        self.assertEqual(self.raw(),(state,events))

    def test_prior_policy_patch_preserves_open_short_and_queued_protection(self):
        import adaptive_forward_paper as module
        signal=journal()
        self.run_cycle(bars(last=19))
        self.run_cycle(bars(last=20),signal)
        current=bars(last=21,entry_open=21)
        self.run_cycle(current,signal)
        before_state,before_events=self.raw()
        self.assertIsNotNone(before_state["sim"]["position"])
        self.assertEqual(len(before_state["queued_stops"]),1)
        with closing(sqlite3.connect(self.path)) as conn:
            historical={**before_state,
                        "policy_source_sha256":module.LEGACY_IMPL_SHA256}
            conn.execute("UPDATE adaptive_account SET state=? WHERE id=1",
                         (json.dumps(historical),))
            conn.commit()
        resumed=self.run_cycle(current,signal)
        state,events=self.raw()
        self.assertEqual(resumed["new_simulated_fills"],0)
        self.assertTrue(resumed["open_position"])
        self.assertEqual(state["sim"],before_state["sim"])
        self.assertEqual(state["queued_stops"],before_state["queued_stops"])
        self.assertEqual(state["active_shadow"],before_state["active_shadow"])
        self.assertEqual([kind for kind,_ in events].count("POLICY_IMPLEMENTATION_PATCH"),1)
        self.assertEqual(events[:len(before_events)],before_events)
        self.assertEqual(state["policy_source_sha256"],module.POLICY_SOURCE_SHA256)
        self.assertEqual(inspect_adaptive(self.path)["pending_protective_changes"],1)

    def test_fixed_control_immediate_same_bar_exit_and_restart(self):
        signal=journal()
        fixed=self.path.with_name("paired-fixed.sqlite")
        def cycle(rows):
            return advance_adaptive_forward(history(rows),signal,
                ledger_path=fixed,policy_mode="fixed",now_unix=rows[-1]["start"]+960)
        cycle(bars(last=19))
        cycle(bars(last=20))
        final=bars(last=21)
        final[-1].update({"open":100,"high":102,"low":65,"close":75})
        result=cycle(final)
        self.assertEqual(result["closed_trades"],1)
        self.assertEqual(result["new_simulated_fills"],2)
        self.assertFalse(result["open_position"])
        self.assertEqual(cycle(final)["new_simulated_fills"],0)
        self.assertEqual(inspect_adaptive(fixed)["closed_simulated_trades"],1)

    def test_no_broker_adapter_and_only_private_adaptive_ledger(self):
        import adaptive_forward_paper as mod
        self.assertFalse(hasattr(mod,"RESTClient"))
        self.assertFalse(hasattr(mod,"create_order"))
        self.assertFalse(hasattr(mod,"PaperLedger"))


if __name__=="__main__":
    unittest.main()
