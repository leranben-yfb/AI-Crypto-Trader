# Research-only BTC pullback hypothesis vs deployed trend confirmation

## Motivation and isolation

The currently running ELMS read-only BTC agent's deployed research model `BTC_TREND_CONFIRM_RESEARCH_0.1` requires 4h, 1h and 15m directions to agree. Its first forward observations were FLAT because 4h was bullish, 1h was mixed and 15m bearish. **Those FLAT decisions are valid and must not be retrospectively changed into paper trades.**

A *separate*, explicitly named model `BTC_PULLBACK_RECLAIM_RESEARCH_0.1` has been added to investigate a different swing-entry hypothesis:

- The main 4h and confirming 1h trends must agree (both BULL or both BEAR).
- Daily must agree or be MIXED, not opposite.
- The 15m trend must be MIXED, showing a potential recovery rather than full trend alignment.
- For LONG, the last 15m close must be **above** its SMA20 while SMA20 remains **below** SMA50. For SHORT, mirrored below SMA20 with SMA20 above SMA50.
- The 1h 20-bar momentum must support the 4h direction, and 1h ATR as a fraction of BTC price must remain within the fixed 0.1%-5% research band.
- A hypothetical 1.5x 1h ATR stop and 2R target are constructed for offline testing. No broker-side stop/order is created.

This is a **predeclared research hypothesis** and does NOT replace the deployed `research_signals.evaluate` function, alter live `shadow_journal`, modify the persistent SQLite forward paper ledger, or enable any Coinbase trade. A mixed 1h trend like the owner's first observed environment remains FLAT under **both** hypotheses.

## Side-by-side offline research on identical historical BTC candles

`historical_backtest.run_backtest` now accepts an **explicit optional research evaluator** while preserving the original evaluator by default. It checks that the evaluator returns `trade_authorized=False` for every decision and fails closed otherwise.

`run_research_model_comparison.py` compares the two fixed hypotheses using the same previously collected OHLC data:

- Each runs on its own uninterrupted historical paper account starting at the same hypothetical equity.
- Baseline fees 0.1% per side and 5 bps slippage per side versus stressed 0.2% per side and 20 bps slippage per side.
- Reports actual historical watch-signal counts, closed simulated trades, hypothetical net P&L/fees/equity, and open/pending exposure.
- Each model's baseline execution also receives its own chronological earlier/later marked-to-market attribution without resetting positions at the time split.
- **No automatic winner selection, tuning or promotion to live paper trading is performed.** A strategy appearing better after examining a dataset can be a backtest selection artifact, not a genuinely validated out-of-sample advantage.

### Offline optional command

Only when reviewing a real saved historical BTC futures candle file:

```powershell
.\.venv\Scripts\python.exe run_research_model_comparison.py --history-file runtime/btc_futures_history.json --equity 10000 --later-fraction 0.30
```

This operation is entirely offline and **does not use the Coinbase API key**, enter orders, or touch `runtime/paper_account.sqlite`. The existing `ELMS-Monitor.cmd` continues executing the original model until a future separately reviewed decision. Even after code updates, this challenger is deliberately NOT connected to the monitor.

## Research validity prerequisites before any possible promotion

A larger independent chronological evaluation sample, complete fees/funding, market-regime diversity, adequate sample size, prespecified acceptance criteria and genuine forward shadow/paper monitoring are necessary. If the original and challenger perform poorly under costs, remaining FLAT can be the correct action. There is no deadline or expectation to force BTC futures orders.

This is software research, not an investment recommendation or a margin/liquidation model. All real trading permissions remain disabled.

### Using the long-running archived BTC research dataset

Once `runtime/btc_market_archive.sqlite` contains **genuinely observed full execution windows and enough earlier completed indicator warmup**, compare both hypotheses over a larger fixed lookback without collecting new exchange data or changing the ongoing monitor:

```powershell
.\.venv\Scripts\python.exe run_archive_backtest.py --archive runtime/btc_market_archive.sqlite --days 7 --equity 10000 --compare-candidates
```

The command refuses incomplete 15m candles or missing 1h/4h/daily warmup rather than calculating artificially optimistic signals. The comparison only analyzes historical hypothetical fills under two cost cases. It cannot certify out-of-sample profitability or select a model for live trading.
