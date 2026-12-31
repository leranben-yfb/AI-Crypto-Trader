# Next BTC milestone: explain FLAT, measure genuine forward evidence

## Verified Windows baseline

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
