# Historical BTC CDE market-only hypothesis comparison (December 31, 2026)

This report reflects the fixed, read-only Coinbase BTC perpetual-style futures OHLC sample ending **2026-12-31 18:00 UTC**, with **288 complete 15-minute execution bars across the preceding three days**. Older indicator warmup has known missing source slots, preserved explicitly; all four timeframes still met contiguous warmup requirements at the first research decision.

The deployment's strict trend-confirmation model and a separate, undeployed pullback-reclaim research challenger were each run on independent continuous hypothetical paper accounts, using identical default sizing and the same original point-in-time candle decisions. No strategy parameters were optimized in this exercise.

## Actual fixed-sample offline outcomes

| Hypothesis | Non-FLAT signals | Completed paper trades | Baseline hypothetical net P&L | Higher-cost stress net P&L |
|---|---:|---:|---:|---:|
| Deployed strict 4h/1h/15m trend confirmation | 17 WATCH_LONG, 0 short | 2 | **+$14.01** | **+$6.41** |
| Undeployed tactical pullback recovery | 5 WATCH_LONG, 0 short | 1 | **-$9.99** | **-$12.52** |

Both started with hypothetical $10,000. Both had **no open or pending positions at this particular sample's end**.

Baseline assumptions: **0.1% fee per side and 5 bps slippage per side**. Higher-cost stress: **0.2% fee per side and 20 bps slippage per side**. In both models all P&L occurred in the later 30% of this historical sample, leaving the earlier segment flat. That concentration underscores how little useful evidence three days provide.

Results were produced by GitHub Actions on the checked-in **market-only** fixture `research_samples/btc_cde_3d_20261231_1800_utc.json`, running the unchanged strict model and the separate challenger code. Github CI has **316 Python tests passing on both Windows and Linux**; the fixture's complete execution-window coverage and lack of live-order authority are tested automatically.

## Interpretation: neither model is approved

The strict model's positive +$14.01 is not proof of a profitable edge. The sample contains **only two completed historical paper trades**, and the prior five-day study had lost approximately $11 on a similarly hypothetical account. Different time periods can reverse outcomes. Costs materially reduce simulated returns and exclude actual futures funding settlements, full venue/clearing fees, maintenance margin, liquidation and executable order-book dynamics.

The challenger performed worse in this small sample, but **one losing trade** does not prove its broader expected value is negative. The correct research decision is **do not promote either model based on this sample**. No automatic selection, live trade authorization or deployed signal modifications have been made.

The data was returned from a connected read-only market feed and archived as a reproducible retrospective study sample. Missing history from longer requested windows was intentionally **not interpolated** or treated as real market action. A complete historical sample is not an untouched out-of-sample experiment; selection of this contiguous period may introduce selection bias.

## Next evidence gate

The real forward paper journal must accumulate actual, timely, deduplicated WATCH signals and simulated fills under a recorded research-code era. The system must then measure multiple independent market regimes, complete cash/fee attribution and source funding coverage before making any strategy or real capital decision. The local ongoing Coinbase monitor remains read-only and is not impacted by this historical comparison.
