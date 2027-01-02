# Next BTC milestone: explain FLAT, measure genuine forward evidence


> **Historical milestone document.** This page preserves earlier development/test snapshots and may mention previous zero-trade counts. For current implementation, latest owner-provided forward paper evidence, next tasks, and cross-chat continuation instructions, use **[CURRENT_PROJECT_STATE.md](CURRENT_PROJECT_STATE.md)**. The owner's Jan 1, 2027 snapshot now includes **one completed simulated short** and **+$15.22 modeled paper P&L**; it is not verified live exchange performance. Check GitHub Actions for the current unit-test count.\n\n## Verified Windows baseline

The owner ran **213/213 Python unit tests** and the one-click `ELMS-Check.cmd` successfully on December 31, 2026. Both supervised read-only Coinbase scans returned `ALREADY_RECORDED FLAT`, no new hypothetical fills, a persistent $10,000 paper account, and an `UP_TO_DATE` saved candle at the time of inspection. The first paper monitor and funding reader remain read-only; account-level futures risk data had previously failed closed. This is functioning infrastructure, **not a proven profitable trading strategy**.

## New signal explainability

The existing original strategy `BTC_TREND_CONFIRM_RESEARCH_0.1` is **UNCHANGED**. Research snapshots now optionally persist their actual 15m, 1h, 4h and 1d trend classifications alongside the original FLAT/WATCH decision and reasons. If a test/legacy observation has incomplete metrics, its trends are recorded as UNKNOWN, never fabricated. Previously saved entries are preserved and considered legacy without trend diagnostics.

`signal_gate_audit.py` counts **actual observed** FLAT/WATCH signals, groups the model's literal recorded FLAT reasons, and summarizes observed timeframe trends. It never manufactures missing 15-minute decisions and does not alter signal thresholds to force trades. The combined foreground research monitor also prints the **actual decision reasons and timeframe trends** for its latest saved observation.

## New conservative paper research maturity report

`research_maturity.py` and `run_research_readiness.py` combine saved offline paper health, observed research signals and finalized funding coverage into a compact diagnostic. **These are provisional evidence-collection targets, NOT a statistically calibrated profitability test:**

- At least 200 genuinely observed research decisions,
- At least 30 closed genuine forward paper trades,
- At least 24 unique actually observed final venue funding hours,
- Up-to-date candle checkpoint at inspection, and no missed observation periods in the recorded window.

The report shows which preliminary sampling objectives remain unmet and the most common reasons for FLAT. `trade_authorized` is hardcoded **FALSE** even when all sampling targets are met. Successful sample counts do **not** prove strategy expected value, adequate futures risk controls, venue approval, or live execution readiness. A separate independent multi-regime out-of-sample profitability/cost analysis, verified exchange maintenance/liquidation/funding rules and a guarded broker execution adapter remain mandatory.

The one-click `ELMS-Check.cmd` now includes the offline `run_research_readiness.py` report automatically after its normal tests, supervised bounded research run, and health inspection. This does not expose the CDP key or change the SQLite ledger.

## Validation — no more routine copy/paste

GitHub Actions runs the Python unit tests automatically on branch commits, which ChatGPT can inspect. The owner only needs to double-click `ELMS-Check.cmd` when a LOCAL Windows/Coinbase integration check is necessary.

If the combined foreground `ELMS-Monitor.cmd` is actively running, do not run the validation launcher simultaneously: both claim the same monitoring locks and the second must halt rather than corrupt state. Stop the monitor with Ctrl+C before testing.

New Python tests cover signal categorization, unknown legacy trends, timeframe capture, and permanent prohibition on live order authorization. Expected count is **229** (213 previously owner-verified, plus 7 signal-gate tests, 7 research maturity tests, and 2 shadow journal tests). The new PowerShell helper itself still requires local execution to confirm Windows behavior.

There is still no live trading support. This change makes the existing model's **reasons for remaining FLAT** observable before making statistically justified strategy improvements.

## December 31, 2026 — 229 Windows tests verified; monitoring-gap correction

The owner ran **229/229 Windows tests** and the full one-click validator. The first completed scan of the 19:00 UTC BTC candle recorded `FLAT` because the actual observed trends were **15m BEAR, 1h MIXED, 4h BULL, 1d MIXED**. The following scan correctly deduplicated the same closed bar. The local hypothetical paper account remained at $10,000, with 0 open positions and fills. A second distinct **finalized** BTC funding hour (19:00 UTC) was recorded with no unknown hourly gaps.

The shadow journal showed **2 missed 15-minute decision periods** earlier in the day. Previous research-readiness logic treated any historic gap as a permanent blocker, even after monitoring later resumes correctly. This has been corrected without erasing or hiding historical data:

- `missed_15m_observation_periods` still reports the **all-time cumulative** count (2 in the owner's latest log).
- `latest_contiguous_observed_15m_candles` now measures only the **current uninterrupted streak** of actual saved 15m decisions, resetting after a missing period.
- `longest_contiguous_observed_15m_candles` reports the best streak seen so far.
- The provisional research-maturity `recent_contiguous_observation_streak` check requires at least **8 consecutive recorded 15m decisions**, while retaining `historic_missing_15m_observation_periods` as an explicit audit statistic. These targets are research-quality heuristics, not statistically validated trading requirements.

No past missing signal is imputed as FLAT or WATCH, no strategy threshold has been changed, and `trade_authorized` remains hardcoded false. Monitoring can recover data-quality standing naturally without falsifying its history.
