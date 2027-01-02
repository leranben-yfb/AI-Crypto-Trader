# Observed BTC trend-confirmation proximity — research diagnostics only

## Why this report exists

The current ELMS BTC monitor has collected genuine `FLAT` research decisions without a single recorded long or short candidate. Before loosening filters, we need to distinguish **lack of agreement across timeframes** from a later momentum/volatility/risk rejection. This diagnostic operates only on **already saved, actually observed** shadow-journal entries.

`observed_trend_gate_diagnostic.py` independently groups the stored 15m, 1h, 4h and daily trend states. It reports both *all-time saved observations* and *only decisions logged by the currently checked-out model-source SHA256*. Legacy observations without trustworthy trend diagnostics are counted as unknown; missing monitoring intervals are never turned into FLAT or trades.

The diagnostic categorizes each observation with usable trends by dominant 4h BULL/BEAR/MIXED. If 4h is BULL or BEAR, it counts how many of 1h/15m confirm the same direction: **neither**, **1h only**, **15m only**, or **both**. It also identifies a directly opposing daily trend and whether full 4h/1h/15m trend agreement was recorded as FLAT because another stage rejected the setup. A 4h MIXED state has **no main direction** and cannot be called a one-filter-away entry.

`run_research_readiness.py` now includes `observed_trend_gate_proximity` with the complete counts. `ELMS-Status.cmd` displays a compact summary:

- **4h trend:** bullish, bearish and mixed counts for current-code observations.
- **Confirmations:** neither, only 1h, only 15m, or both align with the dominant 4h.
- **Unknown trend diagnostics, daily opposition and aligned-but-FLAT** counts.

**Caution:** A row where both 1h and 15m agree with 4h is only *trend-stage aligned*, **not** an entry. The daily veto, 1h momentum sign, ATR band, hypothetical stop/target geometry, actual paper sizing and market-data quality must still pass. The diagnostic never manufactures WATCH signals, paper positions, P&L, or trading authorizations. It does not rank or automatically tune thresholds.

## Publication-grace readiness fix

The original readiness summary only accepted `UP_TO_DATE`, causing `paper_data_current_at_inspection` to appear as an unmet check in the routine two-minute `CLOSE_WITHIN_GRACE` period. A candle closing a minute ago may still be publishing. The new check treats `CLOSE_WITHIN_GRACE` as *not overdue*; it also accepts the explicitly verified `VENUE_CLOSED_SCHEDULED` research state. Actual `CANDLE_BEHIND`, stale heartbeat, data gaps, missing observations and other unmet gates remain independently reported. This alters **reporting only**, never order eligibility or paper execution.

## Operator action

No running monitor or local SQLite database needs to be stopped for this GitHub-only milestone. The new diagnostic appears on the Windows computer **only after a user-controlled pull/restart**, when convenient. The current model's source code, entry decisions, 200 current-observation goal, 30 current-code hypothetical closed-trade goal, and no-live-orders restriction all remain unchanged.

The existing test suite contains independent regression tests for both confirmation components, a mixed main trend, daily opposition, missing legacy values, source-version isolation and normal candle publication grace.
