# BTC signal-research milestone (paper / research only)

As of December 31, 2026 the owner confirmed **all 20 foundational tests passed** and `market_snapshot.py` produced `data_usable_for_research=true` with authenticated Coinbase Futures data. This verifies enough recent closed candles for our technical study, **not** profitable trading, order-entry permissions or safe futures execution.

## New experimental logic

`research_signals.evaluate` consumes the validated 15m/1h/4h/1d closed-candle snapshot. It defaults to `FLAT` and only proposes `WATCH_LONG` or `WATCH_SHORT` if:
- the 4-hour trend is unambiguously bullish or bearish;
- 1-hour and 15-minute trends agree with the 4-hour direction;
- the daily trend is either aligned or mixed, not contradictory;
- 1-hour momentum confirms the direction;
- the 1-hour ATR as a fraction of the price falls within conservative research bounds;
- data-quality and metric-ready gates pass.

Hypothetical stop = 1.5 × hourly ATR from the reference 15m closing price; hypothetical target = 2× that stop distance, solely to visualize a testable hypothesis. **These are arbitrary starting values**, not a demonstrated edge, reliable stops, or recommendations. The returned `trade_authorized` is permanently `false`; no Coinbase order endpoint is imported or called.

The output may include an optional *hypothetical* contract sizing calculation. This is independent of live balance and does not use Coinbase account equity. It does not model funding, fees, slippage, gaps, liquidation, execution or contract-specific margin. Never use that research figure to authorize live orders.

## Windows validation

From `C:\Users\leran\Desktop\AI-Crypto-Trader`:

```powershell
git pull origin feature/coinbase-readonly-foundation
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe research_scan.py --key-file "C:\Users\leran\Desktop\CBONE\cdp_api_key.json"
```

The new tests bring the suite from **20 to 31 unit tests**, pending Windows execution and CI confirmation. The workflow in `.github/workflows/tests.yml` does not use account credentials.

December 31 example: the validated owner's snapshot had 15m BEAR, 1h MIXED, 4h BULL and daily MIXED. The research classifier should choose `FLAT` because the timeframes conflict; it should *not* create a directional trading signal.

## Before real/paper orders

- Obtain sufficient point-in-time historical market data, stable macro inputs, and fee/funding/contract specification history.
- Test explicit measurable strategy rules with walk-forward/out-of-sample validation; reject overfit models.
- Implement paper-only fill simulation with next-bar execution, slippage/fees/funding and stop-gap realism, separate from exchange SDK.
- Verify order permissions, trade preview and venue risk controls only after the engine passes paper tests.
- Build durable per-account state, position reconciliation, emergency flatten logic and GUI before live pilot.

**Do not add live Coinbase order methods to this research milestone.**
