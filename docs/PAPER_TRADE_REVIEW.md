# ELMS BTC — read-only forward hypothetical trade review

**Use on Windows:** double-click `ELMS-Trades.cmd` to print the **last five actual persisted local hypothetical paper trades**. This tool does not call Coinbase, read the private CDP key, stop the monitor, reset the paper account, create a trade, or update `runtime/`.

**Programmatic/offline use:**

```powershell
.\.venv\Scripts\python.exe run_paper_trade_review.py --last 5
.\.venv\Scripts\python.exe run_paper_trade_review.py --last 5 --json
```

The implementation `paper_trade_review.py` first independently audits the persistent hypothetical SQLite paper account, then reads its original INTENT / ENTRY / EXIT events through a SQLite **read-only connection** and consistent read transaction. It replays *accounting calculations only* to verify that the saved event prices, quantities, commissions, gross P&L, net P&L, and paper cash reconcile. It NEVER invents an entry, exit, missed observation or historical candle. A disagreement (including a rare concurrent snapshot race) fails closed and can be retried.

For each **completed** actual saved simulated trade, it reports:

- Whether BTC futures were hypothetically LONG or SHORT, the contract quantity and BTC-equivalent quantity (contract multiplier from the saved paper account);
- Source research candidate ID, observed **signal candle close**, earliest eligible bar start, and the **15m entry and exit candle start times**;
- Modeled short-sale/long-entry and modeled covering/selling exit fills in USD per BTC;
- Proposed hypothetical stop and target prices, and whether the simulated exit was `TARGET` or `STOP`;
- Hypothetical initial notional, **notional divided by pre-entry paper cash** (an effective exposure ratio, NOT actual venue leverage/margin);
- Favorable/adverse underlying price change from simulated entry to exit; estimated gross P&L, both fee charges and net closed-trade P&L;
- Hypothetical realized net return on original paper notional and original pre-entry paper cash, modeled stop distance and target-to-stop geometry;
- Time difference between the **starts of the entry and exit candles**. An OHLC-only target/stop event does **not** disclose its exact intrabar hit time.

## First observed short — arithmetic reconstruction, not new broker activity

The owner previously provided a local simulated ledger report for January 1, 2027:

| Parameter | Value |
| --- | ---: |
| Short position | 2 contracts = 0.02 BTC |
| Modeled entry | $49,095.44 |
| Modeled exit after target touch | $48,237.3208971450 |
| Proposed stop | $49,468.392855 |
| Proposed target | $48,213.214290 |
| Gross modeled P&L | +$17.162382057100 |
| Modeled entry/exit fees | $0.9819088000 / $0.964746417942900 |
| **Net realized hypothetical paper P&L** | **+$15.215726839157100** |
| First entry candle start | 16:15 UTC (11:15 AM ET) |
| Exit candle start | 21:15 UTC (4:15 PM ET) |
| Entry/exit candle-start separation | 300 minutes (5 hours) |
| Notional at entry | $981.9088 |
| Exposure vs starting $10,000 paper account | 0.09819088x (9.819088%) |

The new test `test_reported_first_btc_short_reproducible_in_deterministic_simulator` reconstructs this arithmetic from controlled **synthetic OHLC** matching the published simulated entry/exit conditions. It is an **arithmetic regression**, not a claim that those exact market candles were pulled from the owner's private SQLite file or that Coinbase actually filled orders. The real `ELMS-Trades.cmd` report reads whatever remains in the owner's **current** actual local hypothetical ledger.

## Limits and controls

Trading P&L and stop/target fills are estimates from completed OHLC candles with simplified fees/slippage. Exact trade timestamps, posted funding cash, liquidation, maintenance-margin requirements, maker/taker queue position, spreads and real venue fills are **not** known. A hypothetical exit marked `TARGET` is not a protective exchange stop or target resting on Coinbase. No future live capital decision follows automatically from a positive return.

A 100% win rate based on **one trade** is not statistically useful evidence. The model and risk rules have not been changed to chase additional entries. Continue research sampling across various BTC conditions with a stable current strategy version before any further model comparison.

The local `ELMS-Status.cmd` now also displays the **latest completed simulated trade** at a glance. All code paths are read-only and operate separately from the foreground market-data collector.
