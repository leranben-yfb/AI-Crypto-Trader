# Futures-specific risk research (no order permission)

## Verified baseline: 144 Windows tests and candle timing diagnostics

The user confirmed **144/144 tests passed**. Their offline paper health on December 31, 2026 showed `monitor_heartbeat=STOPPED`, with 2 successful scan cycles, and `expected_candle=CANDLE_BEHIND`: the latest saved candle closed at **18:00 UTC**, while **18:15 UTC** had elapsed more than the configured 120-second publication grace. This was not evidence of a missing Coinbase candle: the supervised monitor was stopped, so paper processing had not run after the newer 15-minute close. `RECENT_CANDLES` reflected a broader age threshold and did not override the precise expected-candle status.

## Added independent hypothetical futures stress calculator

`futures_risk_research.py` is strictly offline and models the mathematical effect of assumed:

- BTC futures position side and number of whole contracts (assumed contract size, default 0.01 BTC);
- adverse underlying price shock;
- entry/exit fee assumptions and adverse slippage;
- signed hourly funding assumption (positive signed rate means longs pay and shorts receive);
- hypothetical account equity and **assumed** maintenance fraction.

The output includes shocked price, estimated price-plus-slippage P&L, entry and exit fees, signed funding cash flow, total hypothetical net P&L, stressed paper equity, an *illustrative* maintenance requirement, and a buffer above/below that assumption.

**Critical:** The module does **not** know Coinbase Derivatives' actual maintenance margin tiers, margin offsets, risk engine, liquidation timing/price, mark/index pricing, hourly funding schedule, fees beyond our assumptions, or trading session rules. Therefore `below_assumed_maintenance` is **not** an exchange liquidation forecast and must not be used to authorize orders. Default funding `0.0001` per hour and maintenance `0.10` are demonstration inputs, **not Coinbase claims**. No margin / liquidation eligibility claims should be made from this calculator.

Research-only CLI:

```powershell
git pull origin feature/coinbase-readonly-foundation
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe run_futures_risk.py --side LONG --contracts 1 --entry 50000 --equity 10000 --adverse-move-pct 5 --hours-held 24 --hourly-funding-rate 0.0001 --maintenance-fraction 0.10
```

The projected suite now has **152 tests** (144 Windows-verified plus eight new risk-calculator tests), pending new Windows validation. The command does not load credentials, use Coinbase network calls or touch the persistent paper account.

## Next research gate

Only after acquiring verifiable official current contract specifications, account-level margin requirements, funding settlement history and fees should we replace these input assumptions with contract-specific data. We also need robust multi-regime out-of-sample returns before any live trade authorization. The original five-day in-sample simulated BTC strategy was negative; these new stress scenarios are engineering diagnostics and not strategy improvements.
