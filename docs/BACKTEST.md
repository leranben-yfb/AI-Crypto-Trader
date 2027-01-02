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

## First real Windows backtest — December 31, 2026

The owner ran the first five-day backtest against locally collected Coinbase BTC perpetual OHLCV. **47 tests passed.** The backtest consumed **479 completed 15-minute bars** and produced 437 FLAT decisions, 42 WATCH_LONG decisions, and 0 WATCH_SHORT decisions. The simulator closed **3 paper trades**, with **$9,988.930357...** ending cash/equity on a hypothetical $10,000 balance, an estimated **-$11.069642... (-0.1107%)** result. No trades were placed with Coinbase. These are *unverified simulation estimates*, not execution results, and the small sample cannot determine strategy profitability. The repeated WATCH_LONG decisions are scans, not 42 distinct orders.

### Research integrity improvement

`paper_analytics.py` now pairs ENTRY and EXIT fills to compute complete round-trip P&L **including BOTH entry and exit fees**, wins/losses, profit factor, closed-cash drawdown, and per-trade attribution. It independently reconciles journal cash changes against the simulator summary; any mismatch fails rather than quietly reporting performance.

Important: closed-cash drawdown is **not** maximum real equity drawdown, and the model still lacks funding, liquidation, maintenance margin and realistic market execution costs. P&L statistics are not meaningful without a larger out-of-sample evaluation. The simulator remains offline and does not support real trading.

On Windows, after pulling the branch and running the expanded **55-test** suite, rerun using the market-data file already saved by the earlier Coinbase request; no new API calls or secret access needed:

```powershell
.\.venv\Scripts\python.exe run_backtest.py --history-file runtime/btc_futures_history.json --equity 10000
```

Share the printed `performance`, `trades`, and `simulator` blocks (without credentials or other private data) to inspect the losses and actual fee impact before any strategy modification.

### Coinbase account fee check (December 31, 2026)

The connected Coinbase U.S. futures fee read returned an Intro-tier `maker_fee_rate=0.00095` and `taker_fee_rate=0.001`, with `has_cost_plus_commission=true`. Thus the research simulator's default `fee_rate=0.001` is near the reported **taker-rate component** for the account at this moment, but **not** proof that the simulation includes all exchange, clearing, regulatory, spread, funding, or other fees. Fees can change; retrieve fresh contract/account fee details before assessing trade economics or sizing. These fee details came from the authorized Coinbase account connection, not from a historical contract-fee database.

## December 31: first trade attribution reviewed

The owner confirmed **55 tests passing** and reran the exact same five-day data. The independent trade journal reconciled:

| Paper trade | Side | Contracts | Exit | Round-trip net P&L |
| --- | --- | ---: | --- | ---: |
| 1 | LONG | 2 | STOP | -$12.7213 |
| 2 | LONG | 1 | TARGET | +$12.3551 |
| 3 | LONG | 1 | STOP | -$10.7034 |

Total: **1 winner / 2 losers (33.3% win rate)**. The **gross simulated result was -$7.0625**, with **$4.0071 in estimated entry/exit fees**, for **-$11.0696 net (-0.1107% on $10,000 hypothetical paper equity)**. Gross losses, rather than fees alone, caused the negative result. Profit factor was approximately **0.527**. This does not support relaxing trading filters or imply anything about long-run expected returns; three trades are not a statistical sample.

### Added offline research: fee and slippage sensitivity

New `cost_sensitivity.py` replays the **same stored historical data**, independently testing four execution-cost assumptions: 0/0, 0.10% plus 5 bps per side, 0.15% plus 10 bps, and 0.20% plus 20 bps. It also reports the underlying BTC price change across the execution window (full equity, unlevered, zero costs); **not** a risk-matched strategy comparison. Because slippage affects fills, different scenarios may have different numbers of completed trades, so do not attribute all differences solely to arithmetic fees.

Run after pulling:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe run_cost_sensitivity.py --history-file runtime/btc_futures_history.json --equity 10000
```

The new four regression tests bring the expected suite to **59**. None of these commands requires Coinbase credentials or can submit orders. Results are saved to `runtime/cost_sensitivity.json`. Cost assumptions are exploratory and omit other Coinbase fees, financing and liquidation.

## December 31 — cost sensitivity confirmed, new daily-fold diagnostic

The owner verified **59 tests passed** and ran offline cost sensitivity on the stored five-day BTC futures history:

| Scenario | Closed trades | Estimated net P&L |
| --- | ---: | ---: |
| Zero fees, zero slippage | 3 | -$5.0589 |
| 0.10% fee, 5 bps slippage per side | 3 | -$11.0696 |
| 0.15% fee, 10 bps slippage per side | 3 | -$15.0768 |
| 0.20% fee, 20 bps slippage per side | 3 | -$21.0875 |

The underlying BTC benchmark fell **0.3446%** over the same sample (unlevered, full-equity and fee-free), but this is **not** a risk-matched comparison. Even zero trading costs would not have made these three paper trades profitable; the results cannot determine expected future performance.

New `daily_folds.py` and `run_daily_folds.py` evaluate **independent one-day slices** of the stored five-day history. All signals are evaluated against data closed by their own timestamp. Each day uses a fresh hypothetical equity balance and resets positions. It is diagnostic only, **not** an investable continuous equity curve, and **not** genuine out-of-sample walk-forward validation.

```powershell
git pull origin feature/coinbase-readonly-foundation
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe run_daily_folds.py --history-file runtime/btc_futures_history.json --equity 10000
```

Four new tests bring the expected suite to **63 tests**. Their Windows execution is pending. Output is stored under ignored `runtime/daily_folds.json`. No Coinbase access or trading permissions are needed.

## December 31: 63 tests passed — comparison of daily folds and continuous daily results

The owner confirmed **63 unit tests passed** and submitted the independent daily-fold run:

| Independent day (UTC) | Closed trades | Mark-to-market estimated P&L | Position open at day end |
| --- | ---: | ---: | --- |
| Dec 26–27 | 0 | +$0.4048 | Yes |
| Dec 27–28 | 1 | -$12.7142 | No |
| Dec 28–29 | 0 | $0.00 | No |
| Dec 29–30 | 0 | $0.00 | No |
| Dec 30–31 | 2 | +$14.0068 | No |

These are **separately reset** daily paper accounts, NOT an additive five-day performance result. The first day retained an unrealized position at its boundary. Changes to the same position across days are only represented correctly by **one continuous replay**, which the original five-day backtest already performs. No day shows a short entry because the current research strategy generated no WATCH_SHORT candidates in this small window.

### New continuous day-by-day mark-to-market report

`historical_backtest.py` now emits a closed-15-minute-bar **equity_curve** for the same uninterrupted paper account (one cash balance and carried positions across the five-day period). `continuous_days.py` transforms that curve into daily boundaries, keeps positions and cooldowns intact, and verifies that the last daily mark exactly equals the full backtest ending equity. Day-to-day P&L is calculated from changes in **mark-to-market equity**; open positions are not forced closed at day boundaries. Each window also reports its available candle coverage and opened/closed trades.

```powershell
git pull origin feature/coinbase-readonly-foundation
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe run_continuous_days.py --history-file runtime/btc_futures_history.json --equity 10000
```

Four additional regression tests bring the expected suite to **67 tests**, pending confirmation on the owner's Windows machine. The report is written to ignored `runtime/continuous_days.json`. The first daily window can be one candle short because the original backtest interval began partway through an aligned 15-minute period; `complete_candle_coverage` makes this visible rather than implying complete coverage.

Important: the daily equity curve only marks **candle closing prices**, not intrabar highs/lows or liquidation risk. The experiment is in-sample, excludes actual contract funding, changing exchange margin requirements and execution costs beyond assumed fees/slippage, and is not real trading performance.

## December 31 — continuous daily P&L verified; next read-only shadow journal

The owner confirmed **67 tests passed**. The continuous five-day report reconciled exactly to the original hypothetical **-$11.0696428364** result with ending paper equity **$9,988.9303571636** and 3 closed paper trades. Maximum **closed-15m-bar** equity drawdown was **$21.12586553** (not a true intrabar or liquidation-aware maximum drawdown).

| Continuous slice (UTC) | MTM change | Entries | Exits | Position at end |
| --- | ---: | ---: | ---: | --- |
| Dec 26–27 | +$0.4048 | 1 | 0 | Open |
| Dec 27–28 | -$13.1261 | 0 | 1 | Flat |
| Dec 28–29 | $0.00 | 0 | 0 | Flat |
| Dec 29–30 | $0.00 | 0 | 0 | Flat |
| Dec 30–31 | +$1.6517 | 2 | 2 | Flat |

The first window contained 95/96 possible completed bars due to the source window boundary. Unlike the independently reset daily folds, this is one continuous hypothetical account and **daily changes sum to the complete five-day P&L**.

### Read-only, restart-safe shadow research journal

`shadow_journal.py` and `run_shadow_once.py` add an intentionally narrow next step toward continuous paper operation: use the existing **read-only** CDP key for one research scan, record its resulting FLAT / WATCH candidate at most once per completed 15m candle, and persist it to `runtime/shadow_decisions.json`. An exclusive lock blocks concurrent writers. Atomic file replacement protects journal state. Failed/stale market data, out-of-order scans, and conflicting same-candle decisions fail closed. No orders are created, no paper positions are maintained yet, and no polling/scheduling service is installed.

```powershell
git pull origin feature/coinbase-readonly-foundation
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe run_shadow_once.py --key-file "C:\Users\leran\Desktop\CBONE\cdp_api_key.json"
```

The new nine focused tests bring the expected total to **76**, pending verification on the owner's Windows PC. Run the last command twice in the same 15m candle to verify `RECORDED` followed by `ALREADY_RECORDED`. If a lock file remains after a crash, confirm the previous process is no longer running before removing it. A read-only research decision journal is **not yet** a persistent paper-trading service, validated strategy, or live futures execution system.

### Foreground read-only shadow monitor

For an ongoing **research observation log** (not continuous trading or even a paper position manager), run:

```powershell
.\.venv\Scripts\python.exe run_shadow_service.py --key-file "C:\Users\leran\Desktop\CBONE\cdp_api_key.json" --interval-seconds 60
```

The process checks market quality every minute, appends at most one `FLAT` / `WATCH_LONG` / `WATCH_SHORT` decision per **completed** 15-minute candle, and prints a concise status. Decisions with hypothetical entries, stops and targets are saved only in `runtime/shadow_decisions.json`. Repeated observations of the same bar are idempotent; concurrent writers are blocked. Use **Ctrl+C** to stop. Keep the PC connected and awake only while deliberately running this monitor.

The simulator is **not yet wired** to execute paper fills from this log, and no exchange orders are possible. Observations are not opportunities validated out-of-sample. Four monitoring tests bring the expected suite from 76 to **80** (67 Windows-verified + 13 new shadow tests), pending the owner's Windows run. Never run the one-shot journal script and the monitor simultaneously against the same journal file.
