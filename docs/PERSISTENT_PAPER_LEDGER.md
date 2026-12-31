# Persistent hypothetical paper-account foundation (experimental)

Owner confirmed **95/95 Windows tests passed**, then ran the read-only
`run_shadow_service.py --interval-seconds 60` foreground monitor. Output:
one `RECORDED FLAT` at BTC candle close 2026-12-31 17:30 UTC,
then four `ALREADY_RECORDED FLAT` repeats. Monitor ended with
`No orders were submitted.` This is successful idempotent live polling, not a
paper trading fill or proven trading edge.

## New `persistent_paper.py` module

An independent **SQLite-only** hypothetical account ledger has been committed.
It has **NO Coinbase SDK imports** and **NO call to exchange order APIs**.
All events are local. It is **not yet wired to the shadow monitor**.

The ledger retains, in one SQLite transaction, the last processed 15m
candle watermark, cash, pending paper intent, earliest eligible opening bar,
open hypothetical paper position and simulated closed trade history.
A separate append-only journal records queued intents and simulated
ENTRY / EXIT events. WAL, FULL synchronous writes and `BEGIN IMMEDIATE`
serialize competing local writers; malformed/missing candles roll back the
entire state change. An already processed bar returns `ALREADY_PROCESSED`;
a future bar arriving after a gap fails closed instead of silently marking
the open position at a made-up price.

`enqueue_observed(..., observed_ts=...)` only accepts a signal confirmed
within its original closed 15-minute candle interval and schedules a paper
fill for a candle whose opening timestamp is no earlier than the actual
observation. No retroactive fills. A stable `signal_id` prevents
duplicate intents after a restart. It will refuse a new conflicting intent
while a pending or open position exists.

Existing account parameters (hypothetical starting equity, assumed fee and
slippage) cannot be changed just by reopening the same database. Paper
position and closed trade history persist across process restarts.

The first implementation carries nine new synthetic SQLite tests covering
restarts with an open simulated position, pending orders, duplicated signals
and bars, missing candles, parameter mismatches, malformed OHLC data and
protective stop exits. No trading recommendation or live orders are involved.

## Local validation

```powershell
git pull origin feature/coinbase-readonly-foundation
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

**105 tests are expected**: the owner had verified 95; one bounded-monitor
test and nine persistent-ledger tests are not yet Windows-confirmed.

The new ledger is a **foundation only**. It is NOT safe to run as an
autonomous forward paper trader yet because it is not wired to a
point-in-time-candle persistence/recovery feed, does not include all venue
funding/margin/fees/liquidation rules, and does not have robust transaction
reconciliation or long-horizon out-of-sample validation.

Do **not** fund Coinbase or introduce trade-enabled keys for this stage.
