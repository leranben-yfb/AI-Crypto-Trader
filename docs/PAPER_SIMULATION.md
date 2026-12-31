# Paper execution research — first simulator

The user's Coinbase desktop read-only market snapshot passed all four timeframe quality checks on December 31, 2026. The initial signal classifier returned `FLAT` as designed when 15m/1h/4h disagreed. All **31 prior tests passed on the Windows PC**.

`paper_simulator.py` is a **purely offline** model; it never imports the Coinbase SDK, never creates orders and never reads the user's account. It is designed to accept a chronologically increasing sequence of **completed** 15-minute BTC future candles, plus external hypothetical paper signals.

- Signals are queued *after* a completed bar; fills can happen only at the *next* bar's open.
- Simulates one position at a time, whole contracts, long and short.
- Models entry/exit fees and slippage via configurable estimates.
- When an OHLC bar hits both target and stop, assumes the **stop occurs first**, avoiding optimistic tie-breaking.
- When a held position gaps past its stop, uses the adverse opening price before applying slippage.
- Rejects missing, duplicate, out-of-order or malformed bars; rejects overlapping paper orders.
- Tracks cash, equity including open unrealized P&L, and closed-trade event records.

**Important limitations:** stops are assumed to fill after modeled slippage; real exchange gaps can be worse. No funding cash flows, overnight-margin changes, liquidation, order-book effects, minimum tick rounding, partial fills, real exchange fees, or financing are implemented. Tests are synthetic and do not demonstrate strategy profitability. It is not yet a functioning continuously running trading bot or full historical backtester.

## Run tests

```powershell
git pull origin feature/coinbase-readonly-foundation
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

There are **40 expected tests**: 31 previously Windows-verified plus 9 new paper-simulator tests. Run them before merging or building integrations.

## Next implementation gate

1. Add durable historical candle collection and timestamped as-of inputs suitable for realistic walk-forward tests.
2. Build an offline backtest runner that calls the same signal classifier *only with data available as-of each bar*; do not pass the latest full-history metric snapshot into old timestamps.
3. Integrate real contract margin/fee/funding and failure scenarios into simulated fills.
4. Implement persistent paper event journal with restart/idempotency protection.
5. Connect simulated positions to an independent read-only live polling service, then eventually build the simple PySide6 interface.

No live account capital or trade-enabled credential is required.
