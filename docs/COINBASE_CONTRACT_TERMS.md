# Coinbase BTC US perpetual contract snapshot — reference values only

On December 31, 2026, the read-only Coinbase product details source was queried for `BIP-20DEC30-CDE` (`FUTURE`). The market-wide fields shown then were:

- **BTC contract multiplier:** 0.01 BTC per contract.
- **Minimum price increment:** $5.
- **Funding interval:** 3600 seconds (hourly).
- **Latest reported final funding rate:** 0.000018 as a fraction, associated with **2026-12-31T18:00:00Z**. The precise time when the local research snapshot was sampled is not an exchange-reported timestamp; the adjacent JSON `observed_at_utc` minute is approximate.
- **Reported intraday rates:** long 0.100079 (10.0079%), short 0.0999811 (9.99811%).
- **Reported overnight rates:** long 0.21025 (21.025%), short 0.256625 (25.6625%).
- **Reference contract expiry metadata:** 2089-12-30T16:00:00Z, `contract_expiry_type=EXPIRING`. CDE's perpetual-style metadata may contain a compatibility reference expiry. Do **not** assume this is a real economic maturity or a reason to close a position.

The source is a read-only snapshot of Coinbase product data, **not proof of the account's futures trading approval or its current margin requirement**. These reported intraday and overnight rates are indicative contract terms, not necessarily the actual exchange maintenance-margin thresholds or liquidation model. The latest final funding rate is **not a guaranteed future hourly rate**. Rates and contract rules may change. Confirm fresh account-level data before any eventual live deployment.

The official Coinbase documentation describes hourly calculated funding, more substantial overnight margin requirements, and venue-dependent futures margin and liquidation calculations:
- https://help.coinbase.com/en/coinbase/derivatives/us-perpetual-futures-overview
- https://help.coinbase.com/en/coinbase/derivatives/us-derivatives-leverage-margin
- https://help.coinbase.com/en/derivatives/perpetual-style-futures/funding-rate
- https://help.coinbase.com/en/derivatives/perpetual-style-futures/margin-and-clearing

## New offline contract-terms study

`venue_terms.py` consumes a timestamped saved snapshot and computes **illustrative required collateral** using the product's explicitly reported intraday/overnight long and short rates. This never computes or claims a liquidation price and never confuses margin with projected profit or loss. It also shows the funding-dollar amount **for one hour if the single reported final rate hypothetically repeated**, not a projection of actual future funding payments.

For an illustrative $50,000 reference BTC price and one 0.01 BTC contract ($500 notional):
- Intraday long collateral estimate: **$50.0395**.
- Overnight long collateral estimate: **$105.125**.
- Intraday short collateral estimate: **$49.99055**.
- Overnight short collateral estimate: **$128.3125**.
- If the last final positive 0.000018 funding rate were repeated for one hour on unchanged $500 notional: hypothetical LONG pays **$0.009**, SHORT receives **$0.009**. This ignores actual settlement timing and exchange cash movement.

Run offline:

```powershell
git pull origin feature/coinbase-readonly-foundation
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe run_venue_terms.py --price 50000 --contracts 1
```

**158 tests expected**: owner previously verified 152; six new reference-snapshot tests have been added. GitHub and Windows validation pending.

## Important modeling separation

- `futures_risk_research.py` remains an explicit *hypothetical scenario* engine with operator-selected funding and maintenance fractions. Those assumptions have **not** been replaced with the product rates.
- `venue_terms.py` reports the actual read-only Coinbase product fields as sampled. They are not customer-specific buying power or maintenance margin, and they are **not** trade authorization.
- A production-quality futures risk engine still needs the authenticated account margin state, instrument session calendars, hourly funding history, true fee/clearing schedules, varying margin requirements and risk controls. The existing BTC strategy has not established a positive edge out of sample.
