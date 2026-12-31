"""SQLite-backed *hypothetical* paper account with restart-safe candle processing.

The database stores cash, open position, pending intent, candle watermark,
and an append-only fill event log in the SAME SQLite transaction. NO Coinbase
SDK, account read, order placement, exchange reconciliation or network use.

This is an experimental persistence primitive, not a live/paper trading daemon.
"""
from __future__ import annotations

import json
import sqlite3
from dataclasses import asdict
from decimal import Decimal
from pathlib import Path

from paper_simulator import PaperOrder, PaperPosition, PaperSimulator
from venue_calendar import confirmed_gap_periods


def _decimal(value):
    d = Decimal(str(value))
    if not d.is_finite():
        raise ValueError("Non-finite paper value")
    return d


def _dump(sim: PaperSimulator, waiting_for: int | None = None) -> str:
    pos = sim.position
    pending = sim.pending
    return json.dumps({
        "version": 1,
        "starting_equity": str(sim.starting_equity),
        "cash": str(sim.cash), "contract_btc": str(sim.unit),
        "fee_rate": str(sim.fee),
        "slippage_bps": str(sim.slippage * 10000),
        "last_bar_start": sim.last_bar_start,
        "last_close": str(sim.last_close) if sim.last_close is not None else None,
        "position": {
            "side": pos.side, "contracts": pos.contracts,
            "entry_price": str(pos.entry_price), "stop": str(pos.stop),
            "target": str(pos.target), "entry_time": pos.entry_time
        } if pos else None,
        "pending": {
            "side": pending.side, "contracts": pending.contracts,
            "stop": str(pending.stop), "target": str(pending.target)
        } if pending else None,
        "pending_eligible_start": waiting_for,
        "closed_trades": sim.trades
    }, sort_keys=True)


def _load(payload: str) -> tuple[PaperSimulator, int | None]:
    d = json.loads(payload)
    if d.get("version") != 1:
        raise ValueError("Unknown paper-account schema")
    sim = PaperSimulator(starting_equity=d["starting_equity"],
                         contract_btc=d["contract_btc"], fee_rate=d["fee_rate"],
                         slippage_bps=d["slippage_bps"])
    sim.cash = _decimal(d["cash"])
    if not isinstance(d.get("closed_trades"), list):
        raise ValueError("Missing paper trade history")
    sim.trades = d["closed_trades"]
    if sim.cash < 0:
        raise ValueError("Paper account has negative cash")
    sim.last_bar_start = d["last_bar_start"]
    sim.last_close = _decimal(d["last_close"]) if d["last_close"] is not None else None
    if d["position"] is not None:
        p = d["position"]
        sim.position = PaperPosition(p["side"], int(p["contracts"]),
                                    _decimal(p["entry_price"]),
                                    _decimal(p["stop"]), _decimal(p["target"]),
                                    int(p["entry_time"]))
    if d["pending"] is not None:
        p = d["pending"]
        sim.pending = PaperOrder(p["side"], int(p["contracts"]),
                                 _decimal(p["stop"]), _decimal(p["target"]))
    if sim.pending is not None and sim.position is not None:
        raise ValueError("Corrupt paper account: pending and position overlap")
    return sim, d["pending_eligible_start"]


class PaperLedger:
    """One paper account per local SQLite file. All writes BEGIN IMMEDIATE."""

    def __init__(self, path: str | Path, *, starting_equity: str = "10000",
                 fee_rate: str = "0.001", slippage_bps: str = "5"):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(str(self.path), timeout=5, isolation_level=None)
        try:
            self.db.execute("PRAGMA busy_timeout=5000")
            self.db.execute("PRAGMA synchronous=FULL")
            self.db.execute("PRAGMA journal_mode=WAL")
            self.db.execute("CREATE TABLE IF NOT EXISTS account (id INTEGER PRIMARY KEY CHECK(id=1), state TEXT NOT NULL)")
            self.db.execute("""CREATE TABLE IF NOT EXISTS events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                kind TEXT NOT NULL,
                bar_start INTEGER,
                payload TEXT NOT NULL)""")
            self.db.execute("BEGIN IMMEDIATE")
            row = self.db.execute("SELECT state FROM account WHERE id=1").fetchone()
            if row is None:
                first = PaperSimulator(starting_equity=starting_equity,
                                       fee_rate=fee_rate, slippage_bps=slippage_bps)
                self.db.execute("INSERT INTO account(id,state) VALUES (1,?)",
                                (_dump(first),))
            else:
                old, _ = _load(row[0])
                if (old.starting_equity != _decimal(starting_equity)
                    or old.fee != _decimal(fee_rate)
                    or old.slippage * 10000 != _decimal(slippage_bps)):
                    raise ValueError("Existing ledger parameters differ; refusing reset")
            self.db.execute("COMMIT")
        except Exception:
            if self.db.in_transaction:
                self.db.execute("ROLLBACK")
            self.db.close()
            raise

    def close(self):
        self.db.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        self.close()

    def _read(self):
        row = self.db.execute("SELECT state FROM account WHERE id=1").fetchone()
        if row is None:
            raise ValueError("Paper account missing")
        return _load(row[0])

    def snapshot(self) -> dict:
        sim, eligible = self._read()
        return {"mode": "LOCAL_PAPER_LEDGER_NO_BROKER",
                "simulator": sim.summary(), "last_bar_start": sim.last_bar_start,
                "pending_eligible_start": eligible}

    def _save(self, sim, eligible, events):
        self.db.execute("UPDATE account SET state=? WHERE id=1", (_dump(sim, eligible),))
        for kind, bar_start, record in events:
            self.db.execute("INSERT INTO events(kind,bar_start,payload) VALUES (?,?,?)",
                            (kind, bar_start, json.dumps(record, sort_keys=True)))

    def enqueue_observed(self, order: PaperOrder, *, signal_close: int,
                         observed_ts: int, signal_id: str) -> dict:
        """Record ONLY a legitimately observed candidate. Never fill retroactively."""
        if (signal_close % 900 or observed_ts < signal_close
            or observed_ts >= signal_close + 900):
            raise ValueError("Missing, misaligned or late observed signal")
        if not signal_id or len(signal_id) > 150:
            raise ValueError("Invalid idempotency ID")
        self.db.execute("BEGIN IMMEDIATE")
        try:
            sim, eligible = self._read()
            existing = self.db.execute(
                "SELECT payload FROM events WHERE kind='INTENT' AND json_extract(payload,'$.id')=?",
                (signal_id,)).fetchone()
            if existing is not None:
                prior = json.loads(existing[0])
                same_request = (
                    prior.get("signal_close") == signal_close
                    and prior.get("observed_ts") == observed_ts
                    and prior.get("side") == order.side
                    and prior.get("contracts") == order.contracts
                    and prior.get("stop") == str(order.stop)
                    and prior.get("target") == str(order.target)
                )
                if not same_request:
                    raise ValueError("Conflicting details for duplicate signal ID")
                self.db.execute("COMMIT")
                return {"status": "ALREADY_QUEUED"}
            # First opening no earlier than actual observation (ceil to 15m).
            first_eligible = ((observed_ts + 899) // 900) * 900
            if first_eligible <= signal_close:
                first_eligible = signal_close + 900
            if sim.last_bar_start is not None and first_eligible <= sim.last_bar_start:
                raise ValueError("Paper signal would require an already processed opening")
            sim.enqueue(order)
            detail = {"id": signal_id, "signal_close": signal_close,
                      "observed_ts": observed_ts,
                      "eligible_bar_start": first_eligible,
                      "side": order.side, "contracts": order.contracts,
                      "stop": str(order.stop), "target": str(order.target)}
            self._save(sim, first_eligible, [("INTENT", signal_close, detail)])
            self.db.execute("COMMIT")
            return {"status": "QUEUED", "eligible_bar_start": first_eligible}
        except Exception:
            self.db.execute("ROLLBACK")
            raise

    def advance_over_confirmed_venue_closure(self, bar) -> dict:
        """One ATOMIC transition from prior real candle to next real candle.

        Nontradable intervals are not manufactured as OHLC, fills or signals.
        A crash cannot leave the account at a fake 'last processed' candle
        because the closure marker and first genuine reopened candle commit
        together. Fail closed on ANY open or pending paper exposure.
        """
        self.db.execute("BEGIN IMMEDIATE")
        try:
            sim, eligible = self._read()
            previous = sim.last_bar_start
            if previous is None:
                raise ValueError("Cannot bridge closure before initial real candle")
            periods = confirmed_gap_periods(previous, bar.start)
            if sim.position is not None or sim.pending is not None or eligible is not None:
                raise ValueError("Exposure exists across venue maintenance; manual paper review required")
            # Synthetic timestamp is private to this transaction, used only
            # to satisfy simulator's strict monotonic 15m step check. The
            # persisted watermark always denotes the ACTUAL reopened candle.
            sim.last_bar_start = bar.start - 900
            fills = sim.advance(bar, seconds=900)
            if fills or sim.position is not None or sim.pending is not None:
                raise ValueError("Unexpected simulated fill across closed venue")
            marker = {"type":"VENUE_CLOSED","time":bar.start-900,
                      "previous_real_bar_start":previous,
                      "next_real_bar_start":bar.start,
                      "unobserved_nontradable_candles":periods}
            self._save(sim,None,[("VENUE_CLOSED",bar.start-900,marker)])
            self.db.execute("COMMIT")
            return {"status":"PROCESSED","bar_start":bar.start,
                    "events":[],"snapshot":sim.summary(),
                    "confirmed_nontradable_candles_skipped":periods}
        except Exception:
            if self.db.in_transaction:
                self.db.execute("ROLLBACK")
            raise

    def advance(self, bar, *, seconds: int = 900) -> dict:
        """Process a single completed bar atomically, or refuse a duplicate/gap."""
        self.db.execute("BEGIN IMMEDIATE")
        try:
            sim, eligible = self._read()
            if sim.last_bar_start is not None:
                if bar.start == sim.last_bar_start:
                    self.db.execute("COMMIT")
                    return {"status": "ALREADY_PROCESSED", "bar_start": bar.start}
                if bar.start != sim.last_bar_start + seconds:
                    raise ValueError("Missing or out-of-order paper candle")
            if sim.pending is not None and eligible is None:
                raise ValueError("Corrupt paper pending intent")
            # Pending signal is NOT fillable until the first candle that opens
            # at or after its real observation time.
            deferred = None
            if sim.pending is not None and bar.start < eligible:
                deferred = sim.pending
                sim.pending = None
            fills = sim.advance(bar, seconds=seconds)
            if deferred is not None:
                if sim.position is not None or sim.pending is not None:
                    raise ValueError("Unexpected conflicting paper position")
                sim.pending = deferred
            if sim.pending is None:
                eligible = None
            self._save(sim, eligible, [(item["type"], bar.start, item) for item in fills])
            self.db.execute("COMMIT")
            return {"status": "PROCESSED", "bar_start": bar.start,
                    "events": fills, "snapshot": sim.summary()}
        except Exception:
            self.db.execute("ROLLBACK")
            raise

    def events(self) -> list[dict]:
        return [{"kind": kind, "bar_start": start, "payload": json.loads(payload)}
                for kind, start, payload in self.db.execute(
                    "SELECT kind,bar_start,payload FROM events ORDER BY id")]
