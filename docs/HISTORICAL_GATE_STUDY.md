# Historical BTC research gate funnel — fixed model, offline

## Purpose

The continuous read-only BTC paper monitor is collecting real observations, but its first observed configurations were `FLAT` because 15m and 1h trend measurements did not confirm the bullish 4h direction. **Do not change the deployed entry thresholds merely to force paper trades.**

`historical_gate_study.py` now calculates how often the **unchanged** `BTC_TREND_CONFIRM_RESEARCH_0.1` model returns `FLAT`, `WATCH_LONG`, or `WATCH_SHORT` over a saved research-history file. It counts the **literal recorded reasons for FLAT**, the four-timeframe trend combinations, and the number of data-quality failures. It evaluates each 15-minute decision using only candles actually *closed* by that timestamp, including 1h, 4h, and daily indicators.

The final 30% of those chronological decisions is reported separately from the earlier 70%, so we can see how signal *frequency* changes across the two parts of the sample. This split is **descriptive** and is **not a genuine untouched out-of-sample experiment** if model thresholds were developed using overlapping historical data. No fills, profit estimates, trading instructions, or Coinbase account access result from this audit.

## Run entirely offline

If the local research history file `runtime/btc_futures_history.json` already exists, run:

```powershell
.\.venv\Scripts\python.exe run_historical_gate_study.py --history-file runtime/btc_futures_history.json --holdout-fraction 0.30
```

The CLI reads the history file only. It does **not** contact Coinbase, read the local CDP key, touch `runtime/paper_account.sqlite`, modify the live shadow journal, or change any real-time research decision.

A short collected window can be inconclusive. The history collector supports a bounded maximum 21 research days; longer true out-of-sample regimes would require another data acquisition and validation plan. If this history file is unavailable, preserve the existing paper logs and use saved `runtime/paper_sync_latest_history.json` instead; do **not** create fabricated history.

## Progress and safety

- The most recent user-verified Windows suite had 229 successful tests and the read-only monitor reported all FLAT decisions with no paper fills.
- The historical signal funnel adds six unit tests (expected suite count: **239**, including four recently committed continuity tests pending Windows validation).
- GitHub Actions verifies the Python code; PC-specific Coinbase reads and historical runtime data are not available through the connected GitHub repository.
- Keep `ELMS-Monitor.cmd` running only during supervised sessions, and leave trade-enabled Coinbase permissions **OFF**. Never commit local runtime snapshots or credential JSONs to GitHub.
