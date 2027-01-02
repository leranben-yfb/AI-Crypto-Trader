# Fixed market-only BTC futures research sample (December 31, 2026)

The `research_samples/btc_cde_3d_20261231_1800_utc.json` file contains **only historical public/market-wide OHLCV**, returned by the connected Coinbase product-candle read for US CDE `BIP-20DEC30-CDE`. No private account snapshots, balances, positions, API key, or trades are present. The sample is fixed to **2026-12-31 18:00 UTC**, with the three immediately preceding days reserved for historical execution decisions.

The collected multi-timeframe lookbacks include earlier warmup to permit point-in-time indicators:
- 15m: six days of requested history, **574** actually returned bars and **two unavailable older warmup slots**.
- 1h: eight days, **191** returned bars and **one unavailable older warmup hour**.
- 4h: 21 days, **126** returned bars without gaps in the requested window.
- 1d: 103 days, **103** returned bars without gaps in the requested window.

The **three-day 15m execution interval (Dec 28 18:00 UTC to Dec 31 18:00 UTC)** has all **288 expected completed 15m candles**. The missing earlier warmup slots were intentionally preserved, not interpolated, and the study's first decision passed the strict requirement of at least 51 contiguous closed candles on each required timeframe.

This is a market-data sample as reported by the connected read-only feed; its source should not be treated as an independently verified authoritative settlement record. The historical warmup gaps may reflect exchange sessions, provider behavior, missing data or revisions, and **do not establish a Coinbase outage**.

The repository's Linux CI now runs the fixed unchanged strict trend and separate, undeployed pullback-reclaim hypothesis against this saved input under the same two cost scenarios. Windows CI also tests the same fixture with fail-closed validation.

Results from these three days are **in-sample / retrospectively selected**, not a genuinely untouched out-of-sample experiment, and may be statistically meaningless if only a few trades occur. Do not tune or automatically promote whichever model appears better. Funding and true liquidation/clearing costs are not included; no live order entry is possible.

### Reproduce offline

```powershell
.\.venv\Scripts\python.exe run_research_model_comparison.py --history-file research_samples/btc_cde_3d_20261231_1800_utc.json --equity 10000 --later-fraction 0.30
```

The script has no network or private-credential requirement and does not touch the current local paper account. The original Coinbase read-only paper monitor remains on its existing model.
