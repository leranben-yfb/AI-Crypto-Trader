# BTC historical strategy robustness: trading costs and trade concentration

## Purpose

The BTC futures monitoring engine remains READ ONLY and has collected genuine completed-candle FLAT research decisions. Before implementing live order execution, we need evidence that its fixed strategy does not depend on a single lucky hypothetical trade or on optimistically low fees.

`strategy_robustness.py` reruns the **unchanged** `BTC_TREND_CONFIRM_RESEARCH_0.1` strategy across four already-established fee/slippage assumptions using exactly the same saved historical candles:

| Research condition | Fee per side | Slippage per side |
|---|---:|---:|
| zero_cost_diagnostic | 0% | 0 bps |
| baseline | 0.10% | 5 bps |
| higher_costs | 0.15% | 10 bps |
| stress_costs | 0.20% | 20 bps |

Each case independently replays **one uninterrupted paper account**; exits and subsequent candidates can differ because execution costs alter fills. The analysis reports the number of closed paper trades, estimated fees, closed-trade net P&L, marked-to-market ending equity, open exposure, best/worst completed trades, and gross positive trade P&L contributed by the biggest winner.

The report also shows the arithmetic closed-trade result with the best trade subtracted, but this is NOT a valid counterfactual strategy replay without that trade: removing a trade could change later portfolio state and orders. The research verdict is guarded: open or pending paper exposure, fewer than 30 completed trades, nonpositive outcomes under stress, or dependence on a single best trade prevent a favorable research verdict. Even the best possible verdict is **RESEARCH_CHECKS_PASSED_NOT_VALIDATED** and `trade_authorized=false`.

**The model is not trained or optimized here**, and no threshold is changed to produce more trades. These cost scenarios are research assumptions, not verified complete Coinbase derivatives clearing/commission charges. Venue funding, margin, liquidation and order-book execution remain unmodeled.

### Optional offline run against existing real market history

```powershell
.\.venv\Scripts\python.exe run_strategy_robustness.py --history-file runtime/btc_futures_history.json --equity 10000
```

No CDP private key or Coinbase API is used. The program does not alter the local `runtime/paper_account.sqlite`, the signal journal, or `ELMS-Monitor.cmd`.

## Delivery

- Existing Windows-verified baseline: 229 tests. GitHub tests subsequently passed to 246.
- This milestone adds eight new Python unit/integration tests. Expected total: **254 tests**, verified via GitHub Actions before updating the status.
- GitHub Actions tests are remote repository code tests, not a local Windows/market-data replay. The operator does not need to stop supervised monitoring or paste tests for routine CI.

Live leveraged futures execution must remain disabled until a future independent and sufficiently powered prospective paper record, verified full costs, broker API eligibility, exchange maintenance/liquidation rules and risk-protected order reconciliation exist.
