# Contract-aware BTC CDE stress comparisons — offline research

## December 31, 2026 validated baseline

The owner confirmed **158/158 Python tests passed** on Windows. Running `run_venue_terms.py --price 50000 --contracts 1` against the saved read-only Coinbase product record correctly yielded: **$500** reference notional for 0.01 BTC, intraday collateral reference **$50.0395 long / $49.99055 short**, overnight collateral reference **$105.125 long / $128.3125 short**. The **last final** venue funding rate was **0.000018** associated with 18:00 UTC, which would mean **$0.009 per hour** on a $500 notional if (and only if) it hypothetically repeated unchanged.

These are **not customer-specific, current, maintenance-margin or liquidation requirements**. The archived snapshot's observation minute is approximate; this was not a precisely clocked Coinbase feed capture. The 2089 reference expiry metadata does not establish actual maturity for this perpetual-style product.

## Added: contract-aware adverse-shock research

`contract_aware_stress.py` combines the saved Coinbase product's *reported* intraday and overnight margin **rates** with **user-selected hypothetical adverse BTC price moves**, estimated two-sided fees/slippage, and an explicitly illustrative fixed funding assumption. It reports, separately for each shock:

- hypothetical net P&L and remaining paper equity;
- reported-rate illustrative collateral on the **shocked reference notional**, by intraday versus overnight and long versus short;
- arithmetic equity minus this collateral for illustration only.

The last value is **not liquidation distance, buying power, free collateral or approval to enter a position**. No account-specific maintenance threshold, mark-price behavior, liquidation engine, future funding rate, exchange quote, or venue session is known to this module. It makes **zero Coinbase network requests** and never touches the existing SQLite paper account.

Use the same saved read-only contract snapshot offline:

```powershell
git pull origin feature/coinbase-readonly-foundation
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe run_contract_aware_stress.py --side LONG --price 50000 --contracts 1 --equity 10000 --shocks 0 5 10 --funding-hours 1
```

The expected test count is now **165** (158 Windows-verified plus 7 new contract-aware stress tests), pending Windows validation. Keep `runtime/paper_account.sqlite` intact and the CDP key outside GitHub. Do not translate these research figures into real futures margin approval or trading instructions.

## Remaining research gates

Authentic account-level intraday and overnight margin state, maintenance tier/clearing rules, hourly venue funding settlement history, complete fees, liquidation mechanics, market-session data and validated long-horizon out-of-sample BTC strategy performance are still missing. Until those are independently established, no trade-enabled credentials or live orders should be introduced.
