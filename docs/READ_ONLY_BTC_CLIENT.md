# Restricted Coinbase BTC read-only SDK boundary

All routine ELMS BTC research/paper/finalized-funding foreground launchers now wrap the Coinbase SDK in `ReadOnlyBtcMarketClient`. This facade has an explicit, narrow method surface:

- `get_candles` for the exact US CDE BTC research product `BIP-20DEC30-CDE`, with supported granularity only.
- `get_product` for the exact same futures contract.

It exposes **no order creation, cancellation, account balance, funds transfer, or other exchange adapter method**. Accidental research code attempts to use such a method will produce an `AttributeError` instead of delegating a live trading action. This is an additional engineering guard beyond the user's view-only API key.

**Important limitations:** Python classes are not a security sandbox. Source code that directly imports the Coinbase SDK, reads the user's key, or accesses the wrapped client can circumvent this facade. It does **not** replace the read-only key, protect against malicious code, prove account eligibility, or render actual derivatives execution safe.

The facade is used by `run_research_session.py`, `run_paper_foreground.py`, `run_funding_foreground.py`, and the one-shot `run_paper_sync_once.py` / `run_final_funding_once.py` commands. Other non-trading diagnostics such as the separate account read-only margin checker and the legacy shadow monitor have their own read-only uses; this facade is scoped to the primary BTC research/funding paper pipelines.

No live Coinbase order method has been implemented or enabled; no funded account or trade-enabled credential is required. The primary strategy rules and persistent paper file schema are unchanged.

## Forward study engineering progress

The owner previously verified 229/229 Windows tests. GitHub Actions expanded automated CI to Windows and Linux, with 269 tests passing before this set. Recent changes add genuine read-only forward fill/cash reconciliation, a provisional win-rate sampling interval and strategy code-fingerprint metadata for future observed decisions. Additional regression tests cover the read-only facade. All checks must pass under BOTH operating systems before considering the branch ready for the next supervised local update.

The running Windows monitor uses its existing loaded code until the owner chooses to pull/restart. The feature branch's updated safety wrappers do **not** inject into an already running process.
