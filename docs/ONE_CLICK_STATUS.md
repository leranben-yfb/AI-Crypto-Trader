# ELMS-Status.cmd — no-stop read-only BTC research inspection

On Windows, double-click **`ELMS-Status.cmd`** from the existing AI-Crypto-Trader project folder to view a compact research status without shutting down the currently running `ELMS-Monitor.cmd`. It needs only the already installed `.venv` and the local research files. **No Coinbase credential is opened, no API request is sent, no order is placed, and no research file or paper account is modified.**

The view reports:
- Last saved research-monitor heartbeat state. Heartbeat is NOT independent proof that a process is running; STOPPED/HALTED/STALE statuses are local observations.
- Latest saved paper candle checkpoint status and all-time observed FLAT/WATCH counts.
- Signals actually observed under the *currently checked-out* model-source SHA256 and its latest contiguous 15m source streak. Old-model/legacy observations remain historical audit evidence but do not qualify as current-model evidence.
- Cumulative historical gaps in actual recorded 15m observations; unknown bars are not converted to FLAT.
- Number of actual observed finalized funding hours in the local journal.
- **Completed simulated forward fills**, specifically those linked to the currently loaded research-source revision, plus limited modeled realized net paper P&L and win rate.
- Remaining preliminary evidence-collection objectives. **Passing even all these objectives would not authorize real futures orders.**

The `ELMS-Status.cmd` launcher does not pull GitHub changes, run Coinbase data collection, claim runner locks, perform validation/replay, or open a writable database. Its internal `run_operator_status.py` CLI can also output JSON (`--json`) for offline diagnostics.

**Concurrent update caveat:** Its source, shadow, funding, heartbeat and SQLite reports are individually read-only snapshots, not one transaction across all files. If the monitor commits data in the middle of inspection, the status may fail closed for a transient reconciliation mismatch. Retrying the status view later is safe; do not interrupt the monitor or delete SQLite/lock files.

**Deployment:** New code is only on the feature branch. An existing Windows monitor process does not change automatically. At the next operator-chosen maintenance window, first stop the monitor safely, update the repo from the same feature branch (e.g. use the existing supported `ELMS-Check.cmd` update/validation workflow), then restart it. After that, the separate `ELMS-Status.cmd` can be opened independently for inspection at any time.

**Research-only limitation:** These values are simulated local paper accounting with simplified fill/fees. No authenticated exchange positions, protective exchange stops, funding cash settlement, maintenance margin or liquidation proof are available. No live trading capability is enabled.

## January 1, 2027 — latest paper trade and heartbeat improvement

The read-only status now includes **the latest completed genuine local simulated paper trade**, with direction, contract count, hypothetical fill prices, modeled net P&L and whether the exit was a stop or target. It reads from the owner's **existing** SQLite paper account using read-only connections and cross-reconciles the ledger. The trade output is not a Coinbase brokerage fill. A concurrent new paper fill can cause the snapshot to fail closed; simply retry the status view later rather than stopping or changing the monitor.

A companion one-click **`ELMS-Trades.cmd`** shows the last five recorded completed simulated trades in greater detail. For an offline JSON version use `.\.venv\Scripts\python.exe run_paper_trade_review.py --json`. This separate tool also does not call Coinbase, take monitor locks or edit any local file. See [PAPER_TRADE_REVIEW.md](PAPER_TRADE_REVIEW.md).

The previous heartbeat reader incorrectly flagged an otherwise healthy five-minute research monitor after **180 seconds**. The default staleness threshold is now **720 seconds (12 minutes)**, enough for two normal five-minute intervals plus jitter. `STALE_HEARTBEAT` after that threshold remains an **unverified stale status**, not independent proof a process died. Exact elapsed age is available from the underlying heartbeat report.

These status/reporting changes do **not** change the original BTC model, its risk thresholds or its three-file research source fingerprint. They do not retroactively alter existing simulated trades or the author's private runtime history. As with all staged GitHub changes, they take effect on the owner’s Windows PC only after an intentional future pull; an already running monitor process is not interrupted.
