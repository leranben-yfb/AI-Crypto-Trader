# Coinbase U.S. futures ACCOUNT risk summary — read-only research

The owner verified **165/165 Windows tests passed** and supplied the offline CDE contract-aware stress output. At a $50,000 BTC reference price (1 x 0.01 BTC contract), a LONG position's hypothetical net losses including assumed 0.10% fees per side, 5 bps slippage per side and *one repetition of a prior final hourly funding rate* were approximately:

| Adverse BTC move | Hypothetical net P&L |
|---|---:|
| 0% | -$1.5090 |
| 5% | -$26.4715 |
| 10% | -$51.4340 |

The intraday/overnight collateral arithmetic was based on a **past read-only product snapshot**, not the user's account-level maintenance requirements or liquidation thresholds.

## New read-only account-level information source

Coinbase's authorized U.S. CFM futures balance summary can expose:

- Account futures buying power, available margin, initial margin and liquidation buffer AMOUNT.
- Percentage liquidation buffer (which must never be used by itself).
- Intraday and overnight margin-window measures and their reported margin-level states, **when actually populated**.

On the December 31, 2026 authorized read, a U.S. futures balance summary was available, but **the intraday and overnight margin-window objects were empty**, and available margin/buying power and the liquidation buffer amount were extremely small. A large percentage alone is not a meaningful sign of protective capital. These are private account financial fields, so their complete values are intentionally **not saved in this public repository**.

## Added `futures_account_guard.py`

The new function evaluates an account summary and returns a **RESEARCH-ONLY**, fail-closed diagnostic. It reports unavailable margin fields as UNKNOWN rather than zero, warns on WARNING/DANGER/LIQUIDATION margin levels, checks buying power/available margin against an **illustrative** local threshold, and will never grant `trade_authorized=true`. Even a fully populated positive account snapshot returns `REFERENCE_FIELDS_PRESENT_NOT_AUTHORIZED`, not brokerage permission or a liquidation prediction.

An optional local CLI reads only `get_futures_balance_summary()` using the existing **view/read-only CDP key**. It redacts financial amounts by default and never writes the account response to disk:

```powershell
git pull origin feature/coinbase-readonly-foundation
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe run_futures_account_guard.py --key-file "C:\Users\leran\Desktop\CBONE\cdp_api_key.json"
```

Do not use `--show-amounts` when sharing logs. The default threshold of $50 is **a software research example**, NOT an exchange minimum or trade-sizing recommendation. If no futures summary is available, the diagnostic returns UNAVAILABLE; it must not infer that balances are zero. Error output suppresses private raw SDK exception bodies.

The expected test count is now **176**: 165 verified on Windows + 8 `futures_account_guard` tests + 3 CLI tests. GitHub CI/Windows validation pending. The account remains unfunded for this project; no trade-enabled API credentials or exchange orders are needed.

## Live-trading gate remains closed

The app has not verified customer-specific margin maintenance, tiering, liquidation engine, future funding, all-in futures fees, venue sessions, brokerage protective orders, order identity/reconciliation, or strategy efficacy. The first five-day BTC historical strategy study was negative and too small to establish expected returns.

This account guard is NOT yet connected to the paper-position sizing engine and must NOT be treated as a replacement for actual Coinbase futures risk management.
