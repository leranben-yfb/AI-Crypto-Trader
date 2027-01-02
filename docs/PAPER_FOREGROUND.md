# Supervised read-only BTC paper monitor

## Confirmed Windows baseline (December 31, 2026)

The owner ran **120/120 unit tests successfully**. Coinbase's read-only snapshot/candle sync had previously recorded a FLAT observation at 17:45 UTC and advanced two closed candles into the existing SQLite paper account. The paper balance was unchanged at a hypothetical $10,000; no paper trades or real orders occurred. An experimental five-day historical backtest had lost $11.07 on $10,000, so strategy profitability has **not** been established.

## New bounded foreground polling prototype

`run_paper_foreground.py` reuses `paper_sync.synchronize_once` on the user's Windows computer. Each iteration does the following: fetch read-only Coinbase research data, record a true observation time, fetch completed candles, catch up the existing local SQLite account, and print a compact status with observed signal, new candle count, hypothetical equity, open position flag and total closed paper trades.

It does **not** reset the existing database between cycles. The rest of the application still never sends Coinbase trade orders. No Windows Task Scheduler/Service entry is created and no background automation is installed.

The foreground loop **fails closed**: a missing candle, corrupted paper ledger, overlapping sync attempt, or market-read error halts the process rather than continuing with potentially unreliable positions. The next run must explicitly be started by the owner after inspection. Ctrl+C exits cleanly.

### Run a finite integration smoke test

Only if `run_shadow_service.py` is stopped and no other paper sync is running, execute:

```powershell
git pull origin feature/coinbase-readonly-foundation
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe run_paper_foreground.py --key-file "C:\Users\leran\Desktop\CBONE\cdp_api_key.json" --interval-seconds 60 --max-cycles 3 --days 2 --equity 10000
```

Expected test suite is now **125** (120 user-verified + 5 new bounded-monitor unit tests). After a successful 3-cycle observation run, the CLI terminates by itself and leaves `runtime/paper_account.sqlite` intact. If the same closed 15m candle is encountered multiple times, research signals and paper candles should not be duplicated. If a new candle closes between polls, it may be added once.

To run intentionally without a cycle limit (foreground only):

```powershell
.\.venv\Scripts\python.exe run_paper_foreground.py --key-file "C:\Users\leran\Desktop\CBONE\cdp_api_key.json" --interval-seconds 60 --days 2
```

Use Ctrl+C when finished, keep Windows awake and network connected; the process does not continue when the terminal/PC stops. **Do not run two monitors** or start another old shadow monitor or paper sync against this same journal and ledger simultaneously.

## Not production-ready

A persistent simulated position is never a Coinbase futures position. The monitor has no reliable real-time execution quotes, exchange-side protective stops, margin/liquidation simulator, funding cash-flow accounting, complete fees, historic OOS edge validation, or reconciliation with trade-enabled venue positions. Do not add trading permissions or fund the exchange for this research prototype.

Do not erase the SQLite ledger to recover from a gap or stale history. Investigate the checkpoint first and preserve the journal.
