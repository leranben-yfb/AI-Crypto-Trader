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

- `crypto_market.py`: fetches Coinbase **FUTURE** candles with the official SDK (`get_candles`); 15-minute, 1-hour, native 4-hour (`FOUR_HOUR`) and daily closed candles. The independent 4-hour feed avoids propagating missing 1-hour rows into the higher-timeframe history; offline 1h-to-4h aggregation remains available for cross-checking.
- Discards incomplete bars, checks alignment, duplicated/malformed OHLC, gaps, data count and freshness. The strict gate requires sufficient recent **contiguous** completed bars and freshness for each timeframe. Historical gaps outside that contiguous window remain visible in `history_has_gaps` and `missing_intervals_utc`; they are not silently interpolated. Only the trailing contiguous window contributes to technical indicators.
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

## December 31 continued investigation

The owner verified all **18 initial tests**. Their hourly feed omitted the 2026-12-24 22:00–23:00 UTC candle, which reduced aggregated 4-hour continuity and blocked the initial strict full-history gate. We independently queried the Coinbase-connected data source for the same BTC contract around that interval: both the 1-hour feed and the 15-minute feed omitted observations during the 22:00–23:00 UTC hour; those results did not establish whether an official halt, a no-trade interval, or a data outage caused it. Coinbase explains that missing candle periods can occur when no ticks are available. Never assume a holiday closure without a dated venue notice.

A separate query for **native 4-hour CFM futures candles** returned 185 bars for December 1–31 with **no missing 4-hour intervals**. The code now requests `FOUR_HOUR` directly rather than constructing the production 4-hour dataset from 1-hour candles. Older missing hourly history remains reported, but valid/recent 161 uninterrupted hourly bars suffice for a 50-bar indicator lookback. This does **not** imply verified backtest completeness or any trading edge.

Rerun the Windows tests (now **20**) and snapshot. Verify the actual local SDK accepts `FOUR_HOUR` and that the computed 4-hour trend and 1-hour quality are available. Coinbase/plugin 4-hour availability is not a substitute for a successful desktop run.
