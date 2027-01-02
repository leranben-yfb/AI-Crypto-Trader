# Retrospective BTC continuous paper performance by chronological segment

## Purpose

The deployed read-only BTC research agent has collected repeated FLAT decisions while maintaining a local hypothetical $10,000 paper ledger. Earlier historical experiments (roughly five days, three paper trades) had a negative net simulated return. A correct evaluation needs to determine whether the **unchanged** research rules generated stable results across distinct time intervals, rather than tuning entry rules to force more signals.

`temporal_performance.py` performs **one uninterrupted historical replay** with the existing `historical_backtest.run_backtest`, then divides its completed 15-minute mark-to-market equity curve into earlier/later chronological segments. This method:

- Retains open positions, pending intents, prior cash and cooldown across the split. **No artificial daily/segment equity reset.**
- Reports time-split marked-to-market returns, closed-bar drawdown, new paper entries, completed exits and open-position flags.
- Allocates fills to the segment containing their **execution bar close**. A position that crosses the split contributes marked-to-market P&L to each segment, and its exit is counted in the later segment.
- Reconciles both segments' P&L back to the entire one-pass account and reconciles total exits to original closed-trade count.
- Rejects missing candles and disallows future higher-timeframe indicators from altering previous decisions through the existing point-in-time historical engine.

The 70% / 30% chronological split is a **descriptive analysis, NOT an untouched out-of-sample test**. The model may have been designed after examining overlapping market history. Merely splitting previously researched history doesn't erase data-snooping or demonstrate future profitability. Funding, maintenance margin, liquidation, execution-book dynamics and all-in venue fees remain unmodeled.

## Run offline against a saved real BTC futures dataset

```powershell
.\.venv\Scripts\python.exe run_temporal_performance.py --history-file runtime/btc_futures_history.json --equity 10000 --later-fraction 0.30
```

Or use any existing compatible private history file with 15m, 1h, 4h and daily OHLC bars plus sufficient warm-up. The script **does not connect to Coinbase or touch the persistent live-research paper SQLite ledger**.

GitHub Actions runs the added seven regression tests including a simulated position crossing a temporal boundary without resetting cash, source data gaps, future candles, invalid research inputs and zero brokerage access. **Expected total 246 tests** (previous 239 GitHub CI validated + seven new tests). Actual Windows execution against a genuine saved history can be requested only when results would inform the next strategy research choice.

## Future strategy-readiness work

Require a pre-registered fixed strategy on a longer, independently acquired forward market window, realistic futures funding and costs, multiple regimes and enough genuine completed paper trades for meaningful uncertainty estimates. None of these historical comparisons permit exchange order entry.
