# Capturing finalized BTC CDE hourly funding observations (research only)

## Latest owner-verified results — December 31, 2026

The user confirmed **176/176 Python tests passed**. The new redacted futures-account guard classified the connected U.S. futures account as `BLOCKED_INSUFFICIENT_OR_UNKNOWN`, with `trade_authorized=false`. Intraday and overnight account margin levels were unspecified, available margin and buying power were below an illustrative $50 threshold, and the liquidation-buffer amount was near zero. No private financial amounts were committed. This is a research screen, **not** account eligibility, liquidation modeling or a trading approval. Continue with **unfunded read-only paper development**.

## New actual finalized funding rate observations

For Coinbase Derivatives U.S. perpetual-style BTC future `BIP-20DEC30-CDE`, the read-only `get_product` response includes `future_product_details.funding_rate`, `funding_time`, and hourly interval. For this CDE product, these are the **last finalized venue funding rate** and its associated hour, **not** the next payout timestamp and **not** a complete funding history.

`final_funding_journal.py` adds local persistence of only genuinely observed **final** rates keyed by their source hour, along with a separate `first_observed_utc`. It has an exclusive file lock and atomic replacement, rejects conflicting same-hour data and backwards observations, and counts missing hourly intervals as **UNKNOWN** (never extrapolated or filled). It never calculates actual customer funding payments or looks up private account balances.

Run the view-only one-shot collector:

```powershell
git pull origin feature/coinbase-readonly-foundation
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe run_final_funding_once.py --key-file "C:\Users\leran\Desktop\CBONE\cdp_api_key.json"
```

It stores only product funding observations in ignored local file `runtime/btc_final_funding.json`. Repeating the command while the latest final funding timestamp is unchanged should report `ALREADY_RECORDED`. If one or more hours were missed, the journal explicitly reports their count and **does not invent rates**. It intentionally makes no Coinbase order, transfer or trade-state modifications.

Eight new tests bring the expected suite from **176 to 184**. The next step will be collecting a multi-hour sample to evaluate funding variability and improve retrospective paper P&L, while clearly distinguishing venue funding-rate data from any actual account funding settlement.

**Do not confuse** a single final rate repeatedly observed for many minutes with many hourly samples. A collector running 60 times in an hour may still have only one unique finalized hour. Do not infer or fabricate a complete backfilled historical series.

## Safeguards and limitations

- The private API key stays outside GitHub; no account snapshots, balances or trades are written by the collector.
- No account funding or live trading permissions are required.
- Actual account-specific funding debits/credits, exchange maintenance margin/liquidation and all-in fees remain unknown.
- Historical strategy expectancy remains unproven; the five-day in-sample backtest lost money.
