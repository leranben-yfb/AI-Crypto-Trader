# Genuine forward hypothetical paper-fill audit and code provenance


> **Historical milestone document.** This page preserves earlier development/test snapshots and may mention previous zero-trade counts. For current implementation, latest owner-provided forward paper evidence, next tasks, and cross-chat continuation instructions, use **[CURRENT_PROJECT_STATE.md](CURRENT_PROJECT_STATE.md)**. The owner's Jan 1, 2027 snapshot now includes **one completed simulated short** and **+$15.22 modeled paper P&L**; it is not verified live exchange performance. Check GitHub Actions for the current unit-test count.\n\n## Why this matters

A successful Python unit-test suite does not show whether a Bitcoin trading strategy has any edge. The ongoing read-only monitor has observed valid FLAT market conditions, and no completed forward paper trades had been reported at last local inspection. We need a **strict audit of actual locally saved paper fills**, not more hypothetical winning trades fabricated by test data.

The `forward_paper_audit.py` module reads `runtime/paper_account.sqlite` through an SQLite **read-only connection** and a consistent read transaction. It pairs actual persisted simulated ENTRY and EXIT events, independently checks the account's stored closed trade history, reconciles event-based cash against the durable hypothetical account, and verifies that pending intents cannot be counted as filled trades. It refuses contradictory event records or mutated cash state.

For genuinely completed hypothetical paper trades, it reports:

- Closed trades and entries by LONG/SHORT side;
- Both modeled entry and exit commissions, reconciled net closed-trade P&L and realized paper cash change;
- Distinct paper cash vs marked-to-market hypothetical equity;
- Historical best closed-cash drawdown and profit factor;
- Win rate and an **illustrative Wilson 95% interval**. This mathematical interval assumes independent identically distributed outcomes (an assumption often violated by financial trades) and is **not a strategy expectancy confidence interval**.

For an empty account or zero completed fills, the audit returns `NO_COMPLETED_PAPER_TRADES` and unknown win-rate/profit evidence instead of falsely reporting a 0% or 100% success rate. Even 30 completed trades would be a limited sample, not sufficient to approve live futures orders.

The CLI is offline and safe to run when the monitor is stopped:

```powershell
.\.venv\Scripts\python.exe run_forward_paper_audit.py
```

The ordinary Windows `ELMS-Check.cmd` launcher now also includes the forward-fill audit after the earlier research and health checks. Its `run_research_readiness.py` report includes a small reconciled `genuine_forward_paper_evidence` section; a mismatch with a concurrent advancing local ledger fails closed rather than misrepresenting readiness.

## Record the *actual research code era*

The research model now writes `research_source_sha256` with **new** saved shadow observations. This is a SHA256 fingerprint over line-ending-normalized `research_signals.py`, `crypto_market.py` and `crypto_risk.py` source. The audit groups the different observed code fingerprints, making it possible to tell whether later forward results arose under a different code revision. **No source-signature metadata is invented for older records.** A hash is not a cryptographic authenticity signature, doesn't capture third-party library versions or all external configuration, and does not make research immune to tampering or data snooping.

The original trend-entry rules remain unchanged. Fingerprinting is reporting metadata only; its value never grants order authority.

## Operator workflow and safety

The source-code changes are on the feature branch, and the running Windows foreground monitor continues using the version already launched. No interruption is needed to keep collecting its current signals. During a later intentional update/restart, the new logger will begin recording model fingerprints and the one-click checker will report actual forward fills.

No Coinbase account funding, live keys or exchange order methods are necessary for this milestone. The existing account-level futures margin guard last returned BLOCKED_INSUFFICIENT_OR_UNKNOWN. Simulated bar fills still omit actual financing, venue risk-tier rules, true protective orders and execution latency.

Never equate a paper-fill audit result with realized brokerage performance.

## Research-source fingerprint process-lifetime safeguard

The fingerprint is now captured **once when the shadow-journal module is first loaded into the running Python process**, not reread from the working tree on each scan. Otherwise a user pulling source updates while an old monitor continues executing previously imported functions would silently associate the old running model with the new on-disk code. Subsequent model updates only take effect after the monitor is deliberately restarted and the new code is loaded.

This is a process-start source snapshot, not an independent proof that every loaded function corresponds to that source or that dependencies are identical. Code era comparisons remain a conservative research traceability tool, not a security attestation.

## Current-model evidence isolation (December 31, 2026)

Research maturity now refuses to pool old signal observations with observations produced by today's checked-out research-source revision. The signal audit preserves lifetime decisions and legacy unknown-source counts as before, and additionally reports `current_source_sha256`, `current_source_observed_decisions`, counts per current-source FLAT/WATCH action, and `latest_contiguous_current_source_decisions`.

The **current source** means the strategy, indicator and risk-sizing files currently on disk. Each actual signal's source code hash was frozen when its monitor process loaded. Therefore a Git pull while an older monitor keeps running **does not make the previous version's observations count as current code**. This is conservative by design; new code-era evidence starts to accumulate after an intentional stop/pull/restart, not retroactively.

The provisional 200 observed-decision readiness goal must be satisfied by **the current code era**, and the separate 8-consecutive-observation goal requires consecutive 15-minute actual decisions from that same era. Existing historic sample and missing gap statistics remain visible, but cannot falsely satisfy those gates. These remain **research sample-quality targets**, never sufficient proof of strategy edge or real-order permission. Existing 30 closed-trade and 24 finalized-funding-hour preliminary goals are not automatically attributed to a code era; do not treat those totals as per-version profitability evidence.

No deployed entry decision logic, Coinbase SDK calls, persistent paper accounting or real trading permission changes in this milestone.

## Source-version-isolated closed paper trades

The additional `forward_trade_source_eras.py` read-only auditor now follows the **actual persistent SQLite intent -> simulated ENTRY -> simulated EXIT lifecycle**, links the original intent candle to the genuinely saved shadow decision, validates LONG/SHORT alignment, and assigns the round-trip paper result to the entry's recorded model code SHA256. It cross-reconciles completed trades and their modeled net P&L against the independent forward-paper cash audit.

If the signal source is missing, predates source-fingerprint logging, or belongs to a different model, the completed trade is identified as **UNKNOWN**, not retroactively assigned to today's strategy. Paper fills generated under a prior source fingerprint remain assigned to that prior revision. A missing or contradictory ENTRY/EXIT lifecycle fails closed rather than guessing what the bot traded.

`run_research_readiness.py` now reports `forward_trade_code_eras`, and the preliminary threshold of 30 genuinely closed paper trades must also be met for the **current source code revision**, not just the lifetime combined ledger. The independent historical lifetime trade count remains visible. This does NOT provide genuine exchange trade verification, real funding accounting, liquidation safety, or proof of strategy profitability.

The test suite includes source match, older version, unknown legacy/missing shadow decision, contradictory action, missing ledger, and no-real-order controls. No current runner must be restarted for remote GitHub tests, and none of the user-local SQLite files have been modified through GitHub.
