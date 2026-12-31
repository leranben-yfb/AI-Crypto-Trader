# BTC market research milestone (no trading)

This work builds on the successfully verified read-only Coinbase futures account connection. The exact observed CDE BTC perpetual-style product is `BIP-20DEC30-CDE` (0.01 BTC per contract). The product ID is explicit rather than inferred from an expiry suffix; it must be checked against fresh venue metadata before any future execution.

## Run on the Windows PC

In `C:\Users\leran\Desktop\AI-Crypto-Trader`:

```powershell
git pull origin feature/coinbase-readonly-foundation
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe market_snapshot.py --key-file "C:\Users\leran\Desktop\CBONE\cdp_api_key.json"
```

Use the existing **read-only** CDP key. Keep it outside the repository and never paste the JSON/private key into chat or logs.

## What the new modules do

- `crypto_market.py`: fetches Coinbase **FUTURE** candles with the official SDK (`get_candles`); 15-minute, 1-hour and daily closed candles. Builds UTC 4-hour candles from complete groups of 1-hour bars (Coinbase's Advanced Trade candle granularity list does not provide native 4h).
- Discards incomplete bars, checks alignment, duplicated/malformed OHLC, gaps, data count and freshness. A failed check marks `data_usable_for_research: false` rather than generating a signal from bad input.
- Calculates basic descriptive indicators: 20/50-bar simple moving averages, 20-bar momentum and realized volatility, and 14-bar average true range.
- `crypto_risk.py`: research-only `Decimal` sizing prototype using a whole 0.01 BTC contract, stop-distance budget, independent notional cap, and exposure constraint. It is **not** execution-ready: fees, slippage, maintenance margin, liquidation, stop guarantees, and funding remain outside this estimate.
- `market_snapshot.py`: a one-shot terminal snapshot; no continuous service, orders, WebSocket, model scoring, or persistent credentials.

The tests are synthetic/mock tests and do **not** prove historical data coverage or actual edge. The first Windows run will tell us whether Coinbase's direct BTC perpetual candle endpoint supplies a complete dataset sufficient for research. Coinbase's market-data plugin separately returned six recent one-hour BTC perpetual candles, which supports venue-level availability but does not prove the desktop SDK behavior.

## Next gates (not implemented)

1. Verify the real snapshot's completeness across 15m/1h/4h/1d, especially around venue maintenance intervals.
2. Implement point-in-time historical retention and a candle continuity policy that respects actual exchange trading sessions without inventing missing prices.
3. Add BTC structure, dynamic ranges, cross-asset/macro overlays, and independent walk-forward research; define candidate signals only from completed bars.
4. Build a deterministic order/risk gateway, conservative paper execution simulator, fees/funding and position reconciliation.
5. Only then implement the simple GUI and pursue separate trade-enabled API credentials and a manually approved small live test.

**This milestone cannot enter or exit a trade. It never submits orders or transfers.**

## Verified December 31, 2026 desktop snapshot

The owner ran all **16 original tests successfully**. The local authenticated market snapshot returned 199 completed 15m candles and 199 daily candles without gaps. The 1h sample had **259 candles with one missing historical interval**, which caused one missing aggregate 4h interval and a conservative `data_usable_for_research=false` result. No trades were attempted and no failure of authentication occurred.

The candle-quality diagnostic now prints `missing_intervals_utc` with precise missing start times and `latest_contiguous_count`. Technical indicator calculations use only the final continuous sequence of candles, not a history that bridges a missing period. If that sequence contains fewer than 51 bars, indicator status becomes `INSUFFICIENT_HISTORY`. A historical gap still fails the full strict-quality gate until independently reconciled; the implementation does not fabricate prices.

To inspect the exact missing hour on the owner's Windows machine:

```powershell
git pull origin feature/coinbase-readonly-foundation
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe market_snapshot.py --key-file "C:\Users\leran\Desktop\CBONE\cdp_api_key.json"
```

Look for `missing_intervals_utc` under the `1h` and `4h` blocks. An interval could be missing due to a market-data omission, an interval without prints, or exchange maintenance; **do not guess the cause or auto-fill it**. Resolve against venue data/calendar or explicit targeted refetch before allowing decision use.
