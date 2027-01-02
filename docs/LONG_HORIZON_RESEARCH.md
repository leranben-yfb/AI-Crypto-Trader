# BTC multi-week research archive and cost robustness

This development adds two complementary OFFLINE research capabilities while retaining the exact deployed BTC trend-confirmation model and disabling Coinbase order entry.

## 1. Historical cost and concentration assessment

`strategy_robustness.py` applies the unchanged BTC strategy to four cost regimes (zero cost, base, higher and stress fees/slippage). It audits gross/closed net returns, open-position effects, completed trade counts and the share of positive P&L attributable to the biggest single winner. Replays are independent per cost scenario because costs can change fills and exits, but each uses a **continuous paper account** rather than resetting at day boundaries.

A positive result is **not live-readiness certification**. Default threshold of 30 completed trades is provisional; no sampling target replaces independent statistical validation. Unrealized P&L remains distinct from closed-trade and cash metrics. Funding cash settlement, maintenance margin/liquidation and true execution impact are still unavailable.

## 2. Append-only local historical market archive

Previously, `run_research_session.py` used an overwritten two-day checkpoint of BTC market candles. When a freshly updated **combined foreground research session** starts, it now also records normalized observed Coinbase 15m/1h/4h/daily OHLC into a separate `runtime/btc_market_archive.sqlite` market archive. Its own SQLite transaction ensures that overlapping candles are identical, conflicting corrections fail closed, gaps remain explicit, and a partial archive update never commits. Archive, paper and final funding are **separate transaction scopes**: an archive failure halts the run after any already committed paper/funding changes, which are preserved and never rolled back.

The archive is created only by the **updated local code when restarted**. The user's currently running old monitor is unaffected until they intentionally pull and restart. Do **not** interrupt supervised monitoring just to acquire this feature. Never delete the existing `runtime/paper_account.sqlite` or funding journal.

A new `market_archive_export.py` provides read-only, point-in-time extraction of a longer BTC research window (1–90 days). It rejects incomplete execution candles or absent contiguous historical indicator warmup; it never invents missing data, extrapolates old exchange bars or uses an incomplete higher-timeframe candle. **Newly creating an archive does not magically create months of observations**. The longer archive grows only as the app continues collecting real candles in future sessions; archived past warmup is limited to what read-only Coinbase history actually supplied.

Optional offline CLI after the market archive has enough genuinely collected history:

```powershell
.\.venv\Scripts\python.exe run_archive_backtest.py --archive runtime/btc_market_archive.sqlite --days 7 --equity 10000 --include-cost-stress
```

This command must fail safely with a clear incomplete-history error until seven full days plus sufficient actual higher-timeframe warmup have been archived. It does not access credentials, Coinbase, live orders or current SQLite paper account.

## Verification

- Last owner-verified Windows suite: **229 tests**. GitHub Actions subsequently passed **246** with the chronological paper P&L attribution.
- New historical cost/one-trade concentration robustness: **8 tests**, GitHub Actions passed.
- Append-only market-archive write tests: **6 tests**.
- Read-only archive export tests: **7 tests**.
- Combined-runner archive lifecycle tests: **2 tests**.
- Expected total after this milestone: **269** (246 + 8 + 6 + 7 + 2). The final GitHub CI result is checked in the connected repository rather than requiring the owner to paste test output.

## Safety

Coinbase derivatives account margin guard remains blocked; the system has no validated profitable BTC edge and cannot submit broker orders. All simulated paper fills are simplified closed-bar estimates and lack proven futures funding/maintenance/liquidation/fee behavior. Preserve both trading and research state, and only update the PC monitor when it has been safely stopped at an operator-chosen time.
