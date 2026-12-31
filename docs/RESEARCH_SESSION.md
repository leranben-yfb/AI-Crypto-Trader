# Unified supervised BTC research session (READ ONLY)

## Last owner-verified Windows results (December 31, 2026)

The owner confirmed **199/199 Python tests passed**. The three-cycle finalized funding monitor observed the exact same **2026-12-31 18:00 UTC** final funding rate `0.000018` three times; all were `ALREADY_RECORDED`. Exactly one unique hourly final observation remained, and the collector terminated normally without any trade submission. The paper simulation also remains local-only and has not demonstrated a positive expected trading return.

## Single supervised process: both local collectors

`run_research_session.py` now combines the verified `paper_sync.synchronize_once` and `run_final_funding_once.collect_latest` with ONE read-only Coinbase SDK client. Each successful cycle:
1. Collects a 15m research observation, completed BTC candles and advances the EXISTING SQLite hypothetical paper account.
2. Captures the latest **final** CDE BTC funding source hour, de-duplicating the saved `runtime/btc_final_funding.json` journal.
3. Prints a single compact result with paper signal, new candles, hypothetical equity/position, latest final funding hour, unique recorded hours, and unknown gaps.
4. Writes `runtime/paper_monitor_heartbeat.json` for the complete successful cycle.

### Critical process and persistence rules

- A **long-lived paper-monitor heartbeat lock** and separate **funding-runner lock** are BOTH acquired before any collection and held across sleeps. The combined runner thus conflicts with either pre-existing foreground monitor, rather than silently creating two competing owners.
- **Do not run** `run_paper_foreground.py`, `run_funding_foreground.py`, `run_shadow_service.py`, `run_paper_sync_once.py` or `run_final_funding_once.py` concurrently against the same journal and ledger. One-shot collectors don't all take the long-lived locks.
- Paper and funding write to separate persistence stores, so the **two collections are NOT one atomic database transaction**. If funding fails after a successful paper sync, the paper data stays committed. The combined process marks `HALTED`, never claims a successful combined cycle, and the next explicit start safely rechecks source IDs.
- On clean bounded termination or Ctrl+C, heartbeat reports `STOPPED`. A successful cycle heartbeat never guarantees the underlying process is still alive; inspect freshness and process status separately.
- Exceptions fail closed and require manual investigation; no silent retries. Lost observations during downtime are UNKNOWN, not backfilled. Never reset the SQLite account to hide an error.
- This process does **not** run as a Windows service, background task or startup program. The terminal must stay open for continued collection.

## Safe bounded Windows integration test

Ensure all old paper and funding monitors have stopped. Then:

```powershell
git pull origin feature/coinbase-readonly-foundation
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe run_research_session.py --key-file "C:\Users\leran\Desktop\CBONE\cdp_api_key.json" --interval-seconds 60 --max-cycles 2 --days 2 --equity 10000
.\.venv\Scripts\python.exe run_paper_health.py
```

**207 tests expected**, including eight newly added combined-runner tests. GitHub Actions and Windows verification pending. After 2 cycles the paper heartbeat should be STOPPED. Coinbase may still report one unique funding hour (ALREADY_RECORDED), or a genuinely newer finalized source hour; either is legitimate if the source timestamps support it.

For supervised collection beyond two cycles (still foreground only):

```powershell
.\.venv\Scripts\python.exe run_research_session.py --key-file "C:\Users\leran\Desktop\CBONE\cdp_api_key.json" --interval-seconds 300 --days 2 --equity 10000
```

Stop with Ctrl+C. No trade-enabled API key, capital deposit, account permission grant or live trading facility is needed.

## Never confuse research with live trading

All futures positions, margin and stops in this code are *hypothetical*. Real maintenance-margin, liquidation, funding cash settlement, session rules, complete commissions and quote-level execution are not implemented. The connected account guard returned **BLOCKED_INSUFFICIENT_OR_UNKNOWN** in the previous verified run. Continue in read-only research mode.
