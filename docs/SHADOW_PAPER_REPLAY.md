# Observed-signal paper replay — first bridge from shadow journal to paper fills

## Verified before this change (December 31, 2026)

Owner ran **80/80 tests successfully** on Windows. An authenticated, read-only Coinbase shadow scan at 17:15 UTC was recorded as `FLAT`; scanning the same completed bar again returned `ALREADY_RECORDED` and preserved exactly **one** journal entry. This verified durable idempotent decision recording, not trade simulation or profitability.

## Important timing correction

A shadow signal captured at 17:16 UTC based on a candle closing at 17:15 UTC **cannot** honestly claim a simulated entry at the already-started 17:15 candle opening. Therefore newly recorded research decisions include `observed_utc`, the actual observation time. The offline paper replay only permits an entry at the **first subsequent completed candle whose opening timestamp is at or after observation time**, with stop/target validity rechecked at that opening. This adds a deliberate delay compared with the historical backtest's idealized next-open entry. In a real execution product we would eventually need live quotes and an independent broker order adapter to measure decision-to-fill latency.

Old journal records with no `observed_utc` **cannot prove observation time** and are never backfilled into simulated orders. They remain legitimate historical *research observations* and are counted separately. In particular the first FLAT entry already logged on the user's machine can remain unchanged.

`shadow_paper_replay.py` handles only the most recent **contiguous 15-minute market data segment**. It never invents missing candles, accesses the exchange, or performs transactions. It processes the previously observed WATCH signals, sizes hypothetical contracts with the existing research calculator and feeds eligible proposals into the independent offline paper simulator. It rejects late, conflicting or unverified candidates, and reconciles recorded fills against paper cash. It does not yet preserve active paper position state in its own live service: each invocation deterministically **replays the saved history from scratch**.

## Next Windows validation

```powershell
git pull origin feature/coinbase-readonly-foundation
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe run_shadow_paper.py --key-file "C:\Users\leran\Desktop\CBONE\cdp_api_key.json" --days 2 --equity 10000
```

- The expected suite is **89 tests** (80 previously Windows verified + 8 observed-signal replay tests + 1 observation-time test), pending user's execution.
- The final command fetches read-only historical CFM candles, writes `runtime/shadow_recent_history.json`, loads `runtime/shadow_decisions.json` and generates `runtime/shadow_paper_report.json`. It is **not live trading**.
- The first previously logged FLAT observation lacks an observation timestamp and therefore will be counted under `legacy_missing_observation_time`, or similar; this is **expected and safe**.
- A result with zero paper entries is normal unless a new WATCH_LONG/WATCH_SHORT signal has actually been recorded and **subsequent** candles are available. Do not generate pretend historic WATCH signals merely to make the demonstration trade.

To study it later with no Coinbase request:

```powershell
.\.venv\Scripts\python.exe run_shadow_paper.py --history-file runtime/shadow_recent_history.json --equity 10000
```

## Remaining blockers

This is **not** an autonomous paper trader yet, nor a strategy with proven positive expectancy. It lacks a persistent per-account paper position ledger, full signal/candle replay across process interruptions, true contract session/funding and margin/liquidation logic, historical macro vintages, wider out-of-sample research, and an exchange-order boundary. The account stays unfunded; read-only credentials must remain outside the public repo.

## December 31 verification and shadow-observation operations

The owner confirmed **89/89 unit tests passed** on Windows. The `run_shadow_paper.py` read-only replay completed successfully with **479 historical candles**, **zero observed signals carrying verified observation timestamps**, one skipped legacy `FLAT` observation, no paper trades, and unchanged hypothetical $10,000 balance. This is the correct response for the journal currently available and shows no executable strategy edge.

### Next stage: collect genuine forward observations

Do **not** manufacture a historical WATCH_LONG/SHORT to test profitability. Instead, keep the local read-only foreground scanner running for a deliberate observation period, with the PC awake and network connected:

```powershell
git pull origin feature/coinbase-readonly-foundation
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe run_shadow_service.py --key-file "C:\Users\leran\Desktop\CBONE\cdp_api_key.json" --interval-seconds 60
```

Use `Ctrl+C` to stop. This command only records the outcomes of the existing signal classifier (FLAT, WATCH_LONG, WATCH_SHORT) after completed 15-minute candles. It **does not** manage paper positions or place Coinbase orders. It needs your PC to remain running, and is not a background service managed by ChatGPT.

In another PowerShell window, inspect the local research log **without accessing Coinbase**:

```powershell
.\.venv\Scripts\python.exe run_shadow_status.py
```

The updated journal now records `observation_lag_seconds`, `observation_timely_for_same_interval`, and `missed_closed_candles_since_previous`. Gaps mean observations were not made, **not** that the signal was necessarily FLAT. After several fresh observations, rerun:

```powershell
.\.venv\Scripts\python.exe run_shadow_paper.py --key-file "C:\Users\leran\Desktop\CBONE\cdp_api_key.json" --days 2 --equity 10000
```

This processes only legitimately captured signals and the compatible subsequent market bars; it must never invent fills at timestamps earlier than the actual observation. A zero-trade report remains acceptable. The newly added status and gap tests bring the expected suite from 89 to **95 tests**, not yet run on the owner's PC. The prototype remains *read-only and experimental*.

## First journal-status verification — 95 passing tests

The owner verified **95/95 Windows tests passed** and ran `run_shadow_status.py`. The single existing legacy `FLAT` entry, dated 2026-12-31 17:15 UTC, had no saved observation time; the dashboard correctly showed `last_observed_utc=null`. A missed-period count of zero with only one record means only **no observed gap between records**; it is NOT evidence of monitor uptime or that there were no prior outages.

### Bounded, repeatable monitoring smoke test

The optional `--max-cycles` flag allows running exactly three foreground scans and then exiting on its own. One scan each ~30 seconds (no long-running process is left behind):

```powershell
git pull origin feature/coinbase-readonly-foundation
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe run_shadow_service.py --key-file "C:\Users\leran\Desktop\CBONE\cdp_api_key.json" --interval-seconds 30 --max-cycles 3
.\.venv\Scripts\python.exe run_shadow_status.py
```

Expected test total is **96** (95 previously Windows-verified plus the new bounded-monitor regression). Repeated scans in the same 15-minute period should report `ALREADY_RECORDED`. A scan after a new closed candle may report `RECORDED`. Only one monitor process should run against the journal at a time. An older legacy entry's lack of observation time is never rewritten or fabricated. Do not delete the journal to make the dashboard seem healthy. The monitor is a read-only research observer, not a trading bot, and must not be mistaken for a persistent paper-position manager.
