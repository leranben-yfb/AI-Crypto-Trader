# Incident: Coinbase Derivatives New Year's Eve 2026 maintenance

## Confirmed exchange schedule, not a strategy error

Coinbase Derivatives Exchange published a special **Thursday, December 31, 2026, 22:00–23:00 UTC** maintenance window (**5:00–6:00 PM New York / 4:00–5:00 PM Central**) because New Year's Day 2027 falls on Friday. This is recorded on the exchange's official status page, with reference to **Market Notice 26-45**:

- https://status.cde.coinbase.com/
- https://help.coinbase.com/en/derivatives/perpetual-style-futures/contract-specifications

The owner's real, read-only BTC monitor logged **19 successful scans** through **2026-12-31T22:25:55Z**, including 5 finalized funding hours, 484 archived 15m candles, $10,000 hypothetical paper equity and no hypothetical entry. Its next scan halted with `ValueError` reported but with the underlying message intentionally redacted. The exchange's confirmed trading closure directly explains the unavailable closed candles at this time. The *exact internal ValueError origin* was not shown by that historical launcher version and cannot be proven from its truncated trace alone.

The user-local paper account, funding history, and market archive should **not be deleted or reset**. No real Coinbase order was sent.

## Corrected, narrow handling

1. `venue_calendar.py` records **only** the dated, independently confirmed 2026-12-31 22:00–23:00 UTC exchange closure. It does NOT assume recurring closures or invent a broader 2027 venue schedule.
2. During the confirmed closure, `run_research_session.py` updates its status/heartbeat with `CONFIRMED_SCHEDULED_CDE_MAINTENANCE`, **makes no Coinbase calls**, and generates no synthetic FLAT or WATCH decision, OHLC, paper fills or funding hours. It is still a foreground program requiring PC uptime.
3. After reopening, `paper_sync.py` can continue saving **genuine** historical candle and paper-state data when indicators are not yet valid; it explicitly reports `DATA_UNUSABLE_NOT_RECORDED` instead of fabricating a FLAT decision.
4. The durable SQLite paper account may bridge **only the exact closed-session missing candle times**, **only when there is NO OPEN or PENDING simulated paper exposure**, and only **atomically with processing the first genuine reopened candle**. This creates a `VENUE_CLOSED` marker (not a trade/fill) and commits a real-candle watermark. Unexpected gaps, uncertain venue hours or any pending/open exposure still **HALT**, preserving evidence and requiring manual review.
5. The current BTC market metrics can retain genuine older 15m and hourly candles over this **specifically approved non-tradable interval**, without synthesizing OHLC prices or smoothing an unexpected data gap. The underlying missing-candle count remains visible. The offline historical backtest remains unchanged.
6. The candle-schedule UI recognizes this one known closure and does not claim a paper account is missing tradable bars when the last real pre-closure bar is current.
7. `monitor_failure_report.py` saves `runtime/research_last_failure.json` with a **sanitized error code**, stage and last successful scan on future HALTED states. Raw private SDK error strings or credentials are never logged. `ELMS-Status.cmd` can display these known failure details on future incidents.

### After receiving update locally

Once no monitor is running, use the existing `ELMS-Check.cmd` one-click pull/validation. If its Git pull fails because local HEAD is behind (or because a lock exists), do not force-reset/rebase local paper files. Once the check completes successfully, launch `ELMS-Monitor.cmd`. A genuine reopened market candle will be handled without confusing known holiday maintenance with a data outage.

**Caution:** Other unexplained missing candles or venue outages remain fail-closed and will not be inferred from this single dated holiday closure. Actual live trading/protective orders remain disabled. A stopped or HALTED monitor is not proof of lost paper data.
