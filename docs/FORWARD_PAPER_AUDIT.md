# Genuine forward hypothetical paper-fill audit and code provenance

## Why this matters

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
