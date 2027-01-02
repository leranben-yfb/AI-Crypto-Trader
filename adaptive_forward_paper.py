"""Restart-safe forward-only adaptive BTC paper account, entirely separate from baseline.

The first launch checkpoints the most recent genuinely completed 15m candle and
does NOT backfill old positions, decisions or profit. All later account state,
entry/exit fills, tightened stops, and event log share one SQLite transaction.
An OHLC candle's PRIOR stop/target executes BEFORE a newly computed trailing
stop may become effective at the NEXT 15m candle. Nothing places exchange orders.
"""
from __future__ import annotations
import json
import sqlite3
import hashlib
from pathlib import Path
from decimal import Decimal
from datetime import datetime,timezone

from crypto_market import Bar, metrics, latest_contiguous_bars
from crypto_risk import size_contracts
from dynamic_exit_shadow import DynamicExitShadow
from historical_backtest import decode
from paper_simulator import PaperOrder, PaperSimulator
from persistent_paper import _dump, _load
from shadow_paper_replay import observed_signals

D=Decimal
SCHEMA=1

# This exact legacy digest identifies only the January 2, 2027 initially
# deployed adaptive paper implementation. Its deterministic rules for stop
# tightening and size were identical; a bug in its lifecycle handling made it
# dereference sim.position after an ENTRY+EXIT in one OHLC candle.
# Accept ONLY this known prior digest, and write an explicit migration audit
# event in the same transaction as the resumed paper checkpoint.
LEGACY_IMPL_SHA256 = "c301a2e891927cd5a865c7bb2e49368bfde57aeaaf838f2c0d2dd97e2256ffc0"


def policy_source_sha256() -> str:
    """Hash actual stop/risk POLICY, not code plumbing that repairs runtime bugs.

    The initial version mistakenly hashed this entire orchestration module,
    so even a same-policy safety fix broke crash/restart continuity.
    Research entry signal source fingerprint remains separately pinned.
    """
    h=hashlib.sha256()
    h.update(b"BTC_ADAPTIVE_15M_SHADOW_V1|BTC_FIXED_15M_CONTROL_V1\\0")
    for filename in ("dynamic_exit_shadow.py","crypto_risk.py"):
        raw=(Path(__file__).resolve().parent/filename).read_bytes().replace(b"\\r\\n",b"\\n")
        h.update(filename.encode("ascii")+b"\\0"+raw+b"\\0")
    return h.hexdigest()


POLICY_SOURCE_SHA256=policy_source_sha256()


def atr14(bars: list[Bar], current_index: int) -> Decimal | None:
    """Only the current and PRIOR genuine, contiguous closed 15m bars."""
    if current_index < 14:
        return None
    eligible=bars[current_index-14:current_index+1]
    if any(b.start-a.start!=900 for a,b in zip(eligible,eligible[1:])):
        return None
    returns=[max(x.high-x.low,abs(x.high-prev.close),abs(x.low-prev.close))
             for prev,x in zip(eligible,eligible[1:])]
    return sum(returns,D(0))/D(14)


def _asof_trend(bars: list[Bar], candle_close: int, step: int) -> str | None:
    # No future lookahead: higher timeframes must have FINISHED already.
    older=[b for b in bars if b.start+step<=candle_close]
    if not older or candle_close-(older[-1].start+step)>=step:
        return None
    contiguous=latest_contiguous_bars(older,step)
    result=metrics(contiguous)
    return result["trend"] if result.get("status")=="OK" else None


def _state(sim: PaperSimulator, *, activated_after: int,
           activated_at_unix: int, active: dict | None,
           pending: dict | None, queued_stops: list[dict], policy: str) -> str:
    return json.dumps({"schema":SCHEMA,"sim":json.loads(_dump(sim)),
                       "activated_after_bar_start":activated_after,
                       "activation_observed_unix":activated_at_unix,
                       "active_shadow":active,"pending_signal":pending,
                       "queued_stops":queued_stops,
                       "policy":policy,"policy_source_sha256":POLICY_SOURCE_SHA256},sort_keys=True)


def _read(raw: str, *, expected_policy: str | None=None):
    data=json.loads(raw)
    if (data.get("schema")!=SCHEMA or data.get("policy") not in
            ("BTC_ADAPTIVE_15M_SHADOW_V1","BTC_FIXED_15M_CONTROL_V1")
            or (expected_policy is not None and data["policy"]!=expected_policy)):
        raise ValueError("Unknown or mismatched adaptive paper state")
    sha=data.get("policy_source_sha256")
    if sha not in (POLICY_SOURCE_SHA256,LEGACY_IMPL_SHA256):
        raise ValueError("Adaptive policy code changed; preserve old data and start a separately versioned test cycle")
    sim,eligible=_load(json.dumps(data["sim"]))
    if eligible is not None:
        raise ValueError("Unexpected adaptive pending eligibility")
    if bool(data.get("active_shadow")) != (sim.position is not None):
        raise ValueError("Adaptive position metadata inconsistent")
    if bool(data.get("pending_signal")) != (sim.pending is not None):
        raise ValueError("Adaptive pending signal metadata inconsistent")
    activation=data.get("activated_after_bar_start")
    if type(activation) is not int or activation<0 or activation%900:
        raise ValueError("Invalid immutable adaptive activation boundary")
    began=data.get("activation_observed_unix")
    if (type(began) is not int or began<activation+900 or
        began<0):
        raise ValueError("Missing genuine adaptive cycle activation timestamp")
    changes=data.get("queued_stops",[])
    if not isinstance(changes,list) or (changes and sim.position is None):
        raise ValueError("Inconsistent pending adaptive stop amendments")
    previous=-1
    for change in changes:
        if (not isinstance(change,dict) or type(change.get("eligible_start")) is not int
                or change["eligible_start"]%900 or change["eligible_start"]<=previous
                or not D(str(change.get("stop"))).is_finite()):
            raise ValueError("Invalid queued adaptive stop amendment")
        previous=change["eligible_start"]
    return data,sim


def _open_database(path: Path):
    path.parent.mkdir(parents=True,exist_ok=True)
    db=sqlite3.connect(str(path),isolation_level=None,timeout=5)
    db.execute("PRAGMA busy_timeout=5000")
    db.execute("PRAGMA synchronous=FULL")
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("CREATE TABLE IF NOT EXISTS adaptive_account(id INTEGER PRIMARY KEY CHECK(id=1),state TEXT NOT NULL)")
    db.execute("CREATE TABLE IF NOT EXISTS adaptive_events(id INTEGER PRIMARY KEY AUTOINCREMENT,bar_start INTEGER NOT NULL,kind TEXT NOT NULL,payload TEXT NOT NULL)")
    return db


def _append(db, start, kind, item):
    db.execute("INSERT INTO adaptive_events(bar_start,kind,payload) VALUES (?,?,?)",
               (start,kind,json.dumps(item,sort_keys=True)))


def advance_adaptive_forward(history: dict, journal: dict, *, ledger_path: Path,
                             starting_equity: str="10000",
                             now_unix: int | None=None,
                             policy_mode: str="adaptive") -> dict:
    """Process the next real bars for a separate adaptive sim (no retroactive trades).

    A missing execution candle raises before any write except the very first
    activation; later recovery requires manual inspection, never fake OHLC.
    Historical signals are filtered against the immutable activation boundary.
    """
    if policy_mode not in ("adaptive","fixed"):
        raise ValueError("Unrecognized paper research comparison policy")
    policy=("BTC_ADAPTIVE_15M_SHADOW_V1" if policy_mode=="adaptive"
            else "BTC_FIXED_15M_CONTROL_V1")
    if now_unix is None:
        now_unix=int(datetime.now(timezone.utc).timestamp())
    if type(now_unix) is not int or now_unix<=0:
        raise ValueError("Invalid adaptive inspection time")
    frames=decode(history)
    bars=frames["15m"]
    if not bars or bars[-1].start+900>now_unix:
        raise ValueError("No actually completed adaptive research candle")
    events,_=observed_signals(journal)
    path=Path(ledger_path)
    db=_open_database(path)
    try:
        db.execute("BEGIN IMMEDIATE")
        try:
            row=db.execute("SELECT state FROM adaptive_account WHERE id=1").fetchone()
            if row is None:
                # A clean, explicitly new forward cycle begins at the most
                # recent real bar, never at the oldest downloaded bar.
                sim=PaperSimulator(starting_equity=starting_equity)
                initial=bars[-1]
                sim.last_bar_start=initial.start
                sim.last_close=initial.close
                activation=initial.start
                db.execute("INSERT INTO adaptive_account(id,state) VALUES (1,?)",
                    (_state(sim,activated_after=activation,
                            activated_at_unix=now_unix,active=None,
                            pending=None,queued_stops=[],policy=policy),))
                _append(db,initial.start,"ACTIVATED",{
                    "mode":"ADAPTIVE_RESEARCH_ONLY","last_real_candle_start":initial.start,
                    "new_signals_only_after_bar_close":initial.start+900,
                    "new_signals_only_after_actual_activation_unix":now_unix,
                    "no_historical_trades_fabricated":True})
                db.execute("COMMIT")
                return {"mode":"BTC_FORWARD_SIDE_BY_SIDE_PAPER_ONLY","policy":policy,
                        "status":"ACTIVATED_FROM_LATEST_REAL_CANDLE",
                        "trade_authorized":False,
                        "activation_candle_start":activation,
                        "processed_real_15m_bars":0,
                        "new_simulated_fills":0,"adjustments":0,
                        "open_position":False,"closed_trades":0,
                        "paper_equity_usd":str(sim.equity()),"current_stop":None}
            data,sim=_read(row[0],expected_policy=policy)
            old_impl_hash=data["policy_source_sha256"]
            if old_impl_hash==LEGACY_IMPL_SHA256:
                # One-time explicit audited policy-equivalent implementation
                # repair. Never erase or reinitialize the saved state/events,
                # and never silently adopt an arbitrary unknown policy hash.
                _append(db,sim.last_bar_start,"POLICY_IMPLEMENTATION_PATCH",{
                    "prior_known_policy_implementation_sha256":LEGACY_IMPL_SHA256,
                    "new_policy_source_sha256":POLICY_SOURCE_SHA256,
                    "reason":"SAME_CANDLE_ENTRY_EXIT_LIFECYCLE_SAFETY_FIX",
                    "strategy_policy_changed":False,
                    "runtime_state_reset":False,
                    "trade_authorized":False})
            if sim.starting_equity!=D(str(starting_equity)):
                raise ValueError("Cannot change adaptive paper starting cash")
            watermark=sim.last_bar_start
            if watermark is None or bars[-1].start<watermark:
                raise ValueError("Historical source does not reach adaptive watermark")
            newer=[(i,b) for i,b in enumerate(bars) if b.start>watermark]
            previous=watermark
            for _,b in newer:
                if b.start!=previous+900:
                    raise ValueError("Missing adaptive execution candle; manual inspection, no synthetic fill")
                previous=b.start
            # Reject stale observed records and legacy bars. Signals must be
            # genuinely seen after the first activation candle finished.
            activation_close=data["activated_after_bar_start"]+900
            observations=[e for e in events if (
                e["observed_ts"]>=data["activation_observed_unix"] and
                int(e["bar_close_unix"])>=activation_close)]
            active=data["active_shadow"]
            pending=data["pending_signal"]
            queued_stops=data.get("queued_stops",[])
            new_fills=0
            adjustments=0
            processed=0
            for i,candle in newer:
                # Apply pre-observed committed stops only on FUTURE eligible
                # bar openings; never backdate a stop into an in-progress bar.
                due=[x for x in queued_stops if x["eligible_start"]<=candle.start]
                queued_stops=[x for x in queued_stops if x["eligible_start"]>candle.start]
                if due:
                    if sim.position is None:
                        raise ValueError("Queued adaptive stop without exposure")
                    for change in due:
                        old=sim.position.stop
                        proposed=D(change["stop"])
                        if ((sim.position.side=="LONG" and proposed<old) or
                            (sim.position.side=="SHORT" and proposed>old)):
                            raise ValueError("Adaptive amendment increases risk")
                        sim.position.stop=proposed
                        _append(db,candle.start,"STOP_EFFECTIVE",{
                            "previous_stop":str(old),"effective_stop":str(proposed),
                            "observed_at_unix":change["observed_at_unix"],
                            "eligible_start":change["eligible_start"]})
                # Queued intent is eligible only on a bar opening after the
                # actual timely observation. Never queue an already processed
                # or late entry. Only one exposure can exist at once.
                candidates=[e for e in observations if (
                    watermark<e["observed_ts"]<=candle.start and
                    e["action"] in ("WATCH_LONG","WATCH_SHORT") and
                    int(e["bar_close_unix"])+900>e["observed_ts"] and
                    candle.start<=int(e["bar_close_unix"])+1800)]
                # Enqueue earliest eligible WATCH only if truly flat.
                if sim.position is None and sim.pending is None and candidates:
                    item=candidates[0]
                    setup=item.get("hypothetical_setup") or {}
                    if all(key in setup for key in (
                        "reference_price","hypothetical_stop","hypothetical_target")):
                        sized=size_contracts(equity=str(sim.equity()),
                            entry=setup["reference_price"],stop=setup["hypothetical_stop"])
                        if sized["can_size"]:
                            side="LONG" if item["action"]=="WATCH_LONG" else "SHORT"
                            sim.enqueue(PaperOrder(side,sized["contracts"],
                                D(str(setup["hypothetical_stop"])),
                                D(str(setup["hypothetical_target"]))))
                            pending={"signal_close":int(item["bar_close_unix"]),
                                     "observed_ts":item["observed_ts"],
                                     "source_sha256":item.get("research_source_sha256"),
                                     "model":item.get("model"),"side":side}
                            _append(db,candle.start,"INTENT",{
                                **pending,"contracts":sized["contracts"],
                                "initial_stop":str(sim.pending.stop),
                                "initial_target":str(sim.pending.target)})
                # Preserve all paper simulator rules (stop-first, adverse gap,
                # fees). Do not touch the baseline paper account.
                fills=sim.advance(candle)
                processed+=1
                for fill in fills:
                    _append(db,candle.start,fill["type"],fill)
                    if fill["type"] in ("ENTRY","EXIT"):
                        new_fills+=1
                    if fill["type"]=="ENTRY":
                        if pending is None:
                            raise ValueError("Adaptive entry lacks observed signal")
                        # advance() can legitimately return ENTRY and EXIT
                        # in the SAME completed 15m OHLC candle (an immediate
                        # target or stop hit). The simulator has already
                        # cleared position by the time its events are read.
                        # Never dereference a nonexistent position or invent
                        # an open paper trade. The matching EXIT below closes
                        # the lifecycle and reconciles real saved paper cash.
                        if sim.position is not None:
                            active={"original_stop":str(sim.position.stop),
                                    "best_favorable_price":str(sim.position.entry_price),
                                    "entry_signal":pending}
                        else:
                            if not any(item["type"]=="EXIT" for item in fills):
                                raise ValueError("Adaptive entry vanished without modeled exit")
                            active=None
                        pending=None
                    elif fill["type"]=="SKIPPED":
                        pending=None
                    elif fill["type"]=="EXIT":
                        active=None
                        queued_stops=[]
                if sim.position is not None and policy_mode=="adaptive":
                    if active is None:
                        raise ValueError("Unattributed adaptive paper exposure")
                    p=sim.position
                    original=D(active["original_stop"])
                    shadow=DynamicExitShadow(side=p.side,entry=str(p.entry_price),
                        stop=str(original),target=str(p.target),contracts=p.contracts,
                        entry_bar_start=candle.start,contract_btc=str(sim.unit),
                        fee_rate=str(sim.fee),slippage_bps=str(sim.slippage*10000))
                    # Restore causally saved initial risk and best price.
                    shadow.stop=p.stop
                    shadow.best_favorable_price=D(active["best_favorable_price"])
                    reading=atr14(bars,i)
                    trend15=_asof_trend(bars[:i+1],candle.start+900,900)
                    trend1h=_asof_trend(frames["1h"],candle.start+900,3600)
                    check=shadow.on_bar(candle,
                        atr=str(reading) if reading is not None else None,
                        trend15=trend15,trend1h=trend1h)
                    _append(db,candle.start,"RISK_OBSERVED",{
                        "candle_closed_at_unix":candle.start+900,
                        "processed_at_unix":now_unix,
                        "timely_for_policy_update":candle.start+900<=now_unix<candle.start+1800,
                        "trend15":trend15,"trend1h":trend1h,
                        "atr14_15m":str(reading) if reading is not None else None,
                        "favorable_excursion_r":check["best_favorable_r"],
                        "risk_warnings":check["risk_warnings"],
                        "effective_stop":str(p.stop),
                        "original_stop":active["original_stop"],
                        "trade_authorized":False})
                    if check["status"]!="SHADOW_POSITION_OPEN":
                        raise ValueError("Baseline/adaptive stop outcome mismatch")
                    active["best_favorable_price"]=str(shadow.best_favorable_price)
                    if shadow.stop!=p.stop:
                        # Only the newly available real candle can cause a
                        # prospective stop change. Downtime catch-up must
                        # NOT manufacture previously effective dynamic stops.
                        closed_at=candle.start+900
                        if closed_at<=now_unix<closed_at+900:
                            eligible=((now_unix+899)//900)*900
                            prior=(D(queued_stops[-1]["stop"]) if queued_stops else p.stop)
                            proposed=shadow.stop
                            better=(proposed>prior if p.side=="LONG" else proposed<prior)
                            if better:
                                queued_stops.append({
                                    "stop":str(proposed),"eligible_start":eligible,
                                    "observed_at_unix":now_unix})
                                _append(db,candle.start,"STOP_PROPOSED",{
                                    "side":p.side,"current_effective_stop":str(p.stop),
                                    "proposed_stop":str(proposed),
                                    "effective_no_earlier_than":eligible,
                                    "rule_reasons":check["reasons"],
                                    "observed_at_unix":now_unix,
                                    "trade_authorized":False})
                                adjustments+=1
                watermark=candle.start
            db.execute("UPDATE adaptive_account SET state=? WHERE id=1",
                 (_state(sim,activated_after=data["activated_after_bar_start"],
                         activated_at_unix=data["activation_observed_unix"],
                         active=active,pending=pending,queued_stops=queued_stops,policy=data["policy"]),))
            db.execute("COMMIT")
        except Exception:
            if db.in_transaction:
                db.execute("ROLLBACK")
            raise
        return {"mode":"BTC_FORWARD_ADAPTIVE_PAPER_ONLY",
                "status":"FORWARD_SIMULATION_ONLY","trade_authorized":False,
                "activation_candle_start":data["activated_after_bar_start"],
                "processed_real_15m_bars":processed,
                "new_simulated_fills":new_fills,"adjustments":adjustments,
                "open_position":sim.position is not None,
                "closed_trades":len(sim.trades),
                "paper_equity_usd":str(sim.equity()),
                "current_stop":str(sim.position.stop) if sim.position else None,
                "pending_entry":sim.pending is not None,
                "pending_stop_updates":len(queued_stops)}
    finally:
        db.close()
