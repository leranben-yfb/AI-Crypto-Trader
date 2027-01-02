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

## Windows validation follow-up

The owner ran the first full persistent-ledger suite: **105 tests, 104 passed and one assertion failed** in `test_account_survives_restart`. The account returned `10000.00` and the test expected literal text `10000`; the amounts are numerically equal. The test has been changed to compare `Decimal` values rather than display formatting, preserving the underlying ledger behavior. During review we also tightened duplicate `signal_id` handling: replay of an identical request remains idempotent, but reusing the same ID with altered side, quantity, stop, target, candle close, or observation timestamp now fails closed.

One additional regression test was added. **106 tests are now expected**, pending the owner's Windows validation. The previous failure did not demonstrate lost cash, but complete test success is still required before treating the persistence layer as verified.

```powershell
git pull origin feature/coinbase-readonly-foundation
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

No Coinbase API requests or trading permissions are required for these tests.

## Owner validation and first offline integration — December 31

The owner re-ran the tests after correcting Decimal formatting and duplicate-ID checks: **106/106 passed on Windows**.

Next, `durable_paper_bridge.py` has been committed to join the **saved** observation journal, **saved** completed 15-minute Coinbase futures candles and the SQLite paper account. It does *not* make a network request or submit any order. At each candle opening, it considers only signals observed by that time, skips FLAT / unverifiable legacy entries, uses the research sizing limits for proposed whole-contract paper entries, and processes that candle through the durable ledger. Pending entries, fills, cash and watermark survive process restarts. Replaying the identical source history is idempotent, while a gap after the stored watermark blocks further progression.

A narrow correction to the paper ledger now permits a genuine signal whose closed-bar timestamp was already processed, **provided its earliest potential fill bar has NOT already been processed**. This fixes the interface between as-observed signals and closed-bar replay without authorizing retroactive fills.

`run_persistent_paper.py` accepts the existing local files only. First run from the repo directory:

```powershell
git pull origin feature/coinbase-readonly-foundation
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe run_persistent_paper.py --history-file runtime/shadow_recent_history.json --equity 10000
```

Run the paper replay command twice with identical history: the second invocation should report **zero newly processed candles** and should not create duplicate fills. With the current two `FLAT` observations, the correct simulated result remains **zero trades**. This command creates `runtime/paper_account.sqlite` and `runtime/persistent_paper_report.json`. Those local files must not be committed. Preserve the SQLite file across restarts; deleting it destroys the paper-account state.

For **fresh data** collected by the separate read-only path (no order methods), first run:

```powershell
.\.venv\Scripts\python.exe run_shadow_paper.py --key-file "C:\Users\leran\Desktop\CBONE\cdp_api_key.json" --days 2
```

Then repeat the local paper ledger command above. Do not backfill missing live observations into imagined WATCH trades. If source candles jump ahead of the persisted watermark, the bridge **fails closed** rather than pretending uninterrupted simulated execution.

**Six new integration tests**, in `tests/test_durable_paper_bridge.py`, bring the expected total to **112**. GitHub Actions' Python unit-test workflow reported **success** for commit `ed8b3b0` containing the new integration; **Windows validation remains pending**. This is a replay prototype, *not* an autonomous continuous paper-trading service, and not a real Coinbase trading bot. No funds or trade-enabled API keys are required.
