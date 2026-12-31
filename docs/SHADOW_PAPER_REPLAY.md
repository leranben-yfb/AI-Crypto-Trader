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
