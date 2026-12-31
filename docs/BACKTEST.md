# First point-in-time BTC futures backtest

The owner verified **40 unit tests** on Windows after the offline paper simulator was added. Next we need to determine whether the experimental alignment model produces realistic signals and whether the historical data feed is complete enough for credible evaluation.

This implementation introduces:

- `historical_data.py`: reads public historical OHLCV through the **read-only** Coinbase Advanced Futures REST SDK in bounded pages, for 15m, 1h, 4h and 1d. Stores only market candles in a JSON file under ignored `runtime/`.
- `historical_backtest.py`: makes an independent signal decision after each **completed 15m bar**, using 1h, 4h and daily candles with end timestamps **no later than the signal timestamp**. No look-ahead to future completed candles is allowed.
- `paper_simulator.py`: simulates fills at the **next 15m bar open**, not at signal time, and conservatively models estimated slippage, fees, intrabar stop-first ambiguity and adverse opening gaps.
- `run_backtest.py`: single command that collects market data and executes the offline backtest; no API calls for orders, account changes or transfers.
- `tests/test_historical_backtest.py`: seven new synthetic tests for historical paging, look-ahead isolation, an offline backtest, missing execution candles, future data exclusion and timeframes. With the existing 40 tests, **47 total are expected**, pending Windows execution.

## Windows commands

Run from `C:\Users\leran\Desktop\AI-Crypto-Trader`:

```powershell
git pull origin feature/coinbase-readonly-foundation
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe run_backtest.py --key-file "C:\Users\leran\Desktop\CBONE\cdp_api_key.json" --days 5 --equity 10000
```

The `--equity 10000` figure is **hypothetical paper capital**, not an instruction to deposit or invest that amount. No money is required and no live orders can be submitted. The read-only CDP key remains in its private Windows location.

The command prints counts and simulated summary performance (if it completes). It saves market data to `runtime/btc_futures_history.json` and the complete paper event journal to `runtime/backtest_result.json` (excluded from Git).

To repeat research *offline* without touching Coinbase:

```powershell
.\.venv\Scripts\python.exe run_backtest.py --history-file runtime/btc_futures_history.json --equity 10000
```

The initial 5-day period avoids the **known December 24, 2026 hourly candle omission** in the recent 15m execution history. Larger windows may be rejected because the backtest refuses missing 15m execution bars; this is intentional. We must independently validate missing sessions and adjust research windows, never invent absent OHLCV. Market-data polling is not a live trading bot or continuous paper trader.

## Interpret results cautiously

- Zero trades is acceptable and may be common with strict multi-timeframe confirmation. Never loosen the model merely to manufacture trading activity.
- Positive simulated net P&L over five days **does not establish an edge**; this is a tiny in-sample period with toy fee/slippage estimates, not walk-forward or market-impact proof.
- Fees, funding, maintenance margin, liquidation, venue halts, changing contract terms, partial fills, order-book depth, position repair, and model calibration remain missing. Stops are simulated, not guaranteed.
- This first backtest neither imports the equities bot runtime nor makes macro claims. Macro integration requires point-in-time historical vintages (release/availability timestamps), otherwise we would leak later economic information into old decisions.
- The signal model reports `WATCH_LONG`/`WATCH_SHORT`, not trading permission; **the backtester treats those solely as simulated candidates**.

## After this run

Evaluate order counts, P&L, losses, gate rejection reasons and data coverage; then add research-only performance attribution, more realistic fee/funding assumptions, and longer dated regime samples without look-ahead. Trade authorization and GUI require separate development and additional explicit safety gates.
