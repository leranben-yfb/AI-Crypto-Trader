# ELMS Crypto Trader — current project state and new-chat handoff

**Last human-provided local status:** January 2, 2027, approximately 9:11 AM Eastern, followed by successfully logged 8:08 AM ET monitor scan and local details of the second hypothetical short. **This is a historical snapshot, NOT a live data feed.** The local Windows collector and private SQLite/JSON files cannot be read from GitHub. For fresh facts ask the owner for a new `ELMS-Status.cmd` output rather than inventing observations.

**Canonical repository:** `leranben-yfb/AI-Crypto-Trader`  
**Development branch:** `feature/coinbase-readonly-foundation`  
**Open review:** https://github.com/leranben-yfb/AI-Crypto-Trader/pull/1 (draft; keep it draft)  
**GitHub CI:** `.github/workflows/tests.yml` runs Python 3.12 on **Windows and Linux**, plus Windows PowerShell 5.1 syntax/validation-logger checks. Consult the latest branch commit's checks for current test count and pass/fail, rather than relying on an old number.

## January 2, 2027 — supervised monitor HALT and tested repair

**Most recent owner-provided REAL LOCAL monitor log:** Scans 10–13 at 2027-01-02 15:41–15:56 UTC succeeded. The original fixed-stop simulator still held its second hypothetical SHORT, with total marked original paper equity rising from ~$10,027.40 to ~$10,032.30 (unrealized estimates, not realized profits). The actual shadow research classifier recorded a new `WATCH_SHORT` at scan 11 (15:46:53 UTC), 4h/1h/15m/daily trends all `BEAR`. At those scans, **both new forward-only paired accounts remained flat at $10,000**, 0 completed trades, 0 new fills. The following monitor cycle **HALTED** with `AttributeError` and sanitized `UNCLASSIFIED_ATTRIBUTEERROR` before reporting that scan. **Its precise stage is still unconfirmed until the owner's local `runtime/research_last_failure.json` is consulted.** The unrelated public futures order-flow process can remain independent.

**Repository investigation identified a reproducible matching failure in the adaptive paper entry lifecycle:** `PaperSimulator.advance()` can legitimately process an `ENTRY` **and a `STOP` or `TARGET` EXIT on the same completed 15m OHLC candle**. The original adaptive bookkeeping processed all events after advance, but dereferenced `sim.position.stop` while parsing the ENTRY even though the simulator had already cleared the position following same-bar EXIT. This raises exactly `AttributeError` and rolls back the adaptive SQLite transaction, explaining the observed class of HALT. We cannot conclusively say this was the owner's specific exception without the sanitized stage, but a deterministic regression now reproduces both immediate STOP and TARGET cases, preserves the paired event/cash history and confirms idempotent restart.

**Fix committed:** `adaptive_forward_paper.py` safely pairs same-bar entry and exit without creating a nonexistent open position; the existing original fixed paper account and Coinbase order protections remain untouched. A previously overbroad policy fingerprint included the *whole orchestration source file*, so a normal implementation bug fix would otherwise block resumption. Its fingerprint now pins only the actual dynamic exit and risk-sizing policy source, and recognizes **only the known January 2 original implementation SHA** with a **single atomic `POLICY_IMPLEMENTATION_PATCH` event**, never silently accepting an unknown strategy/code era or clearing/resetting trades. Both new SQLite accounts retain their genuine activation, signal observations, fills and prior positions across the patch. `adaptive_status.py` recognizes and displays the auditable version migration. This is a safety fix, not a change in ATR, 1R/1.5R thresholds, notional sizing or original model.

**Operational action:** The failed `ELMS-Monitor.cmd` is currently **HALTED**; don't treat its stale heartbeat as a successful live process. After CI success, user should perform an intentional stopped-process `ELMS-Check.cmd` on Windows (fast-forward pull, unit tests, bounded market research, same-ledger resume), confirm `SUCCESS`, then restart a single `ELMS-Monitor.cmd`. To ensure a consistent rollout, also stop/restart the separate public flow window around the update. **Do not delete or reset any local SQLite, funding, shadow decisions, archive, WAL or lock files**. If check fails, share only sanitized stage/code and last nonsecret check lines; no credential file uploads.

## January 2, 2027 — confirmed live same-contract Coinbase WebSocket snapshot

**New owner-supplied genuine Windows result:** `ELMS-OrderFlow-Status.cmd` reported `FRESH_VERIFIED_FUTURES_BOOK_RESEARCH_ONLY`, `VERIFIED_FUTURES_BOOK_STREAM`, same product `BIP-20DEC30-CDE`, zero-second local report age, 106 saved actual public status samples and 50 samples labeled verified depth. Latest reported bid $46,665, ask $46,680, spread 3.2139 bps and displayed resting depth quantity imbalance −0.1381. **This confirms the code can receive a live contract-specific public level2 snapshot/updates**; it does NOT yet establish uninterrupted reliability, real executed trade aggressor feed or profitable prediction. The earlier operator trace showed repeated brief verified intervals interrupted by reconnects, including 5 attempts, with no market_trades `update` rows: 500 snapshot trade rows skipped, zero new trade updates, so `Trade aggressor imbalance: None` and `INSUFFICIENT_CURRENT_EXECUTED_FLOW` are the honest states. Currently observed stream status returned `Sanitized error code: None`, and no stop adjustment was made based on the live feed.

**Operator direction:** Keep main read-only adaptive paper monitor and separate public flow research window running while collecting genuine data. Do not replace missing trade flow with book imbalance or BTC spot; investigate any renewed disconnect using the staged sanitized failure stage/channel/sequence diagnostics. No live orders, no WebSocket-driven protective stop changes.

## January 2, 2027 — first Windows streaming result and follow-up diagnostic update

**Owner's first real public WebSocket status:** After enabling the second `ELMS-OrderFlow.cmd` window, the owner saw `UNVERIFIED_OR_STALE_LIVE_FUTURES_FEED`, `UNVERIFIED_PUBLIC_FEED_RETRYING`, `UNVERIFIED_PUBLIC_WS_STREAM_FAILURE`, 6 saved public status observations and 3 previous **verified futures depth samples**. The updated public stream should not be represented as currently healthy: it briefly obtained a plausible same-contract futures depth snapshot before an unclassified retry. The existing 15m paper monitor is independent and should remain undisturbed.

**New safety/diagnostic patch staged in GitHub:** `stream_failure_diagnostics.py` classifies WebSocket errors by type and fixed source-controlled validation phrase, plus sanitized **error stage, channel and connection sequence**. `run_live_futures_flow.py` publishes this without raw frames or secrets; `ELMS-OrderFlow-Status.cmd` now shows it. The heartbeats subscribe payload now follows Coinbase's official public example (no `product_ids`), while `level2` and `market_trades` stay strictly pinned to `BIP-20DEC30-CDE`. The owner has NOT yet locally pulled/restarted this patched stream; do not assert the connection failure is fixed without the new stage/code from the next live probe. Historical `runtime/futures_flow_samples.sqlite` must remain retained.

## January 2, 2027 — continuously streamed public futures depth/flow research implementation

**New code milestone committed to GitHub, NOT YET LOCALLY STREAM-VERIFIED.** The owner wants faster order-book and executed trade-flow risk monitoring on their actual BTC US futures instrument. Implemented standalone **PUBLIC-only, NO CREDENTIALS, NO ORDERS** Coinbase Advanced Trade WebSocket collector `run_live_futures_flow.py` subscribing to `level2`, `market_trades`, and `heartbeats`, based on official Coinbase documentation. Exact product `BIP-20DEC30-CDE` must deliver a genuine level2 snapshot with proper connection-wide sequence; spot `BTC-USD` must NEVER be substituted. The venue's support for this exact US futures product over public WebSocket remains UNVERIFIED pending the owner's local probe. No live Coinbase access is available through GitHub CI.

**Two-window operator workflow:** Existing `ELMS-Monitor.cmd` runs the separate 15m forward adaptive-vs-control simulated trade test. `ELMS-OrderFlow.cmd` runs an independent genuine live public order-book/market-trades stream in a second supervised foreground window after the owner updates their local code. `ELMS-OrderFlow-Status.cmd` and upgraded `ELMS-Status.cmd` display fresh verified same-contract market depth status (otherwise UNKNOWN/STALE), spread and imbalance, and risk warnings overlaid on the open **hypothetical** adaptive paper position. `runtime/futures_flow_status.json` is atomically updated with sanitized metrics, while `runtime/futures_flow_samples.sqlite` persists derived public market/risk observations to support prospective analysis. Both ignored by Git. Book invalidation on gaps/reconnect, book crossed/invalid, stale timestamps, exchange reject or wrong product fails closed; no private data or actual order handling.

**Additional public market evidence:** On Jan 2 2027 at 14:22:04 UTC, a connected **read-only Coinbase FUTURE product book lookup** returned 5 levels of actual `BIP-20DEC30-CDE` bids/asks (best bid $46,610, ask $46,630). Independent product details confirmed `BTC Perp`, contract size 0.01 BTC and venue `cde`. This confirms **same-product REST order book availability**, not the yet-unverified WebSocket level2 subscription. It cannot establish liquidity/fill outcome or authority to trade, and no account/credential data are stored in the project. See `docs/LIVE_FUTURES_ORDERFLOW.md`.

**SAFETY:** The stream **DOES NOT** change the simulated paper stop, close/resize positions, place exchange orders or attest real trading profitability. Stop adjustments remain the existing completed-15m-candle adaptive rules. Live market-depth research is at incoming WebSocket message cadence, summarized periodically. Future intrabar paper stop management requires verified contract feed, robust point-in-time fill models, independent prospective comparison and risk controls. Read [LIVE_FUTURES_ORDERFLOW.md](LIVE_FUTURES_ORDERFLOW.md) for instructions and failure statuses. The current locally running Windows monitor has NOT been restarted by ChatGPT.

## January 2, 2027 — new forward adaptive research cycle prepared and enabled in GitHub

**Important superseding rollout decision:** The owner specifically requested that the next monitoring run test dynamic position management rather than another static-only experiment. `ELMS-Monitor.cmd` and bounded `ELMS-Check.cmd` now include `--adaptive-shadow` to run a separate forward-only adaptive account AND independent same-start static-control account, alongside the original untouched baseline paper ledger. Every new account starts **FLAT** from its first truly completed candle at its actual LOCAL activation, and only records future genuinely observed signals. The prior original second open short remains in the original baseline and is NOT migrated or rewritten. The adaptive trial uses 15m candle close based R/ATR trailing proposals and explicitly future-effective protective levels; not actual real-time order-book streaming or real trading.

**LOCAL ACTIVATION CONFIRMED January 2, 2027 at 14:11:13 UTC (9:11 AM EST):** Owner posted first actual Windows monitor scan showing `adaptive_paper_status=ACTIVATED_FROM_LATEST_REAL_CANDLE`, `paired_fixed_control_equity_usd=10000`, `adaptive_paper_equity_usd=10000`, zero new-cycle paper entries/fills/closed trades, while the original fixed-stop account continued holding its prior second SHORT. The subsequent `ELMS-Status.cmd` showed **both new accounts active**, adaptive and matched fixed control each $10,000, no adaptive position/stop or risk R reading yet; monitor heartbeat RECENT and paper candle UP_TO_DATE. Historical original account remains 1 closed hypothetical trade +$15.215726839157100, with the second original paper position OPEN. Latest local status reports **172 historical observed 15m decisions, 154 current-code consecutive, 30 WATCH_SHORT, 44 observed finalized funding hours, 8 historical missing observation periods**. The new dynamic test has begun collecting prospectively but cannot report dynamic risk adjustments until it gets a new real trade entry. Old notes below document PRE-activation status.**

**The owner's new trial is running successfully; no need to restart solely to apply further source updates.** GitHub source commits and CI cannot stop its currently running monitor. The owner must follow [ADAPTIVE_FORWARD_CYCLE.md](ADAPTIVE_FORWARD_CYCLE.md): Ctrl+C to stop foreground monitor, run `ELMS-Check.cmd` (fast-forward source + unit tests + bounded local read-only research and both forward trial activations), confirm SUCCESS, then reopen `ELMS-Monitor.cmd`. Avoid parallel checks, do not delete/reset private runtime files. `ELMS-Status.cmd` shows both new hypothetical cycles and effective/pending simulated stops.

**New code boundaries:** `adaptive_forward_paper.py` (two separate SQLite accounts, atomic event/state transaction, source era pin, no historical signal backfill or retroactive stop), `adaptive_status.py` (read-only status), `dynamic_exit_shadow.py` (tested deterministic break-even/trailing policy), `orderbook_flow_shadow.py` (still offline only, no verified live futures depth). `research_signals.py`, `crypto_market.py`, `crypto_risk.py`, `paper_simulator.py` and the original `persistent_paper.py` remain unmodified. No live Coinbase orders.

## 1. Current operational phase

The project is a **personal-use, read-only Coinbase BTC futures research monitor and persistent local hypothetical paper-trading simulator**. It is NOT connected to live exchange order placement. The current official BTC market-data research contract used by source code is `BIP-20DEC30-CDE` with **0.01 BTC contract multiplier**. Any future changes to the exchange product must follow independently verified specifications; a hardcoded product in research does not itself establish entitlement to real trading.

The running Windows monitor is launched through `ELMS-Monitor.cmd`; it performs read-only Coinbase market-data collection, tracks observed closed 15m decisions, collects finalized published funding rates, processes a hypothetical paper ledger, and appends real returned OHLC data to `runtime/btc_market_archive.sqlite`. It is a **foreground** program with ~300-second scan intervals; the PC must remain awake, online and running. Stopping the monitor is intentional via Ctrl+C; do not run a second monitor or `ELMS-Check.cmd` concurrently.

The currently deployed strategy remains **`BTC_TREND_CONFIRM_RESEARCH_0.1`** in `research_signals.py`. The 4h trend direction must be clearly BULL or BEAR, 1h and 15m must confirm, daily cannot oppose, and momentum/ATR, entry geometry and sizing gates must pass. Actions are descriptive `FLAT`, `WATCH_LONG`, `WATCH_SHORT`, NEVER real order instructions. Do not loosen thresholds because of a single profitable simulated trade.

Separate **`BTC_PULLBACK_RECLAIM_RESEARCH_0.1`** is a historical/offline-only challenger, never attached to the live research journal or paper account. The original trend strategy outperformed the challenger on a **three-day historical market-only sample** but that study had only 2 vs 1 closed hypothetical trades and provides no reliable edge.

## 2. Most recent owner-observed evidence (snapshot, not live)

On January 2, 2027, the owner reported the following `ELMS-Status.cmd` values:

| Metric | Last owner-reported value |
| --- | ---: |
| All-time genuinely observed 15m decisions | **168** |
| Same-code genuinely observed 15m decisions | **150** |
| Current-code consecutive observations | **150** |
| All-time recorded `WATCH_SHORT` signals | **30** |
| Recorded `WATCH_LONG` signals | **0** |
| Actually observed finalized funding hours | **43** |
| All-time missing 15m observation periods | **8** |
| Completed simulated forward trades | **1** |
| Completed current-code simulated trades | **1** |
| Hypothetical modeled realized closed P&L | **+$15.215726839157100** |
| Status at time of inspection | `STALE_HEARTBEAT` but paper checkpoint `UP_TO_DATE` |
| Research readiness | `INSUFFICIENT_FORWARD_EVIDENCE` |
| Current paper position | **Open**; second hypothetical short, 2 contracts |

**Heartbeat caveat:** The previous default staleness threshold was 180 seconds even though the primary monitor scans every 300 seconds, so the prior `STALE_HEARTBEAT` result could be a normal between-scans false alarm. The repository has since corrected the reader to 720 seconds. Neither a fresh heartbeat nor an up-to-date paper candle independently proves the process is alive.

The owner independently noticed a BTC short opportunity. The model subsequently produced 30 cumulative observed `WATCH_SHORT` decisions, but these are NOT necessarily 30 different opportunities. Exactly **one** simulated short round trip has completed and reconciled; a **second short is OPEN**. The latest Jan 2 monitor scans 442–445 (12:53–13:08 UTC) confirmed that the paper account had an open position and continued processing candles/funding. During scan 445 the 4h/1h/1d trends were BEAR and the 15m trend was MIXED; the current *new-entry* signal was FLAT even though the previously opened hypothetical short remained in place. The archive reported **4 historic missing 15m candles**, the funding journal **1 unobserved hour**; these must not be imputed.

From the owner's local paper event log (reported to ChatGPT, **not fetched from a connected exchange account**):

| Event | Saved simulated value |
| --- | --- |
| Observed short signal | Candle closed **2027-01-01 16:00 UTC**; observed at **16:04:24 UTC** |
| Hypothetical entry | 2 short contracts, 0.02 BTC equivalent, entry fill **$49,095.44** |
| Entry 15m candle start | **2027-01-01 16:15 UTC** (11:15 AM ET) |
| Proposed stop | **$49,468.392855** |
| Proposed target | **$48,213.214290** |
| Hypothetical exit | **TARGET**, fill **$48,237.3208971450** |
| Exit 15m candle start | **2027-01-01 21:15 UTC** (4:15 PM ET) |
| Gross P&L | **+$17.162382057100** |
| Modeled entry / exit fee | **$0.9819088 / $0.9647464179429** |
| Modeled closed net P&L | **+$15.215726839157100** |
| Initial notional / $10,000 reference equity | About **$981.91 / 9.82% effective notional exposure** |

### Second BTC hypothetical short — most recent locally observed OPEN position (Jan 2, 2027)

The owner later provided a second saved INTENT and ENTRY (NO EXIT recorded in that pasted event log). This position must not be counted as a second completed or profitable trade:

| Event | Saved hypothetical value |
| --- | --- |
| Direction | SHORT |
| Entry | **2 contracts** = 0.02 BTC, simulated fill **$47,101.43750** |
| Initial short notional | **$942.0287500** (~9.42% of $10,000 reference equity) |
| Proposed stop | **$48,054.464290** (fixed in original live paper simulator) |
| Proposed target | **$45,176.071420** (fixed in original live paper simulator) |
| Modeled entry fee | **$0.9420287500** |
| Exit | **NOT OBSERVED** in the owner's latest paper events |
| Latest monitor equity | **$10,016.802448089157100** at scan 445 (not a closed-trade profit) |

The owner now requests **continuous adaptive risk evaluation**: tightening stops, price break-even, ATR trailing, order-book depth and directional flow. A shadow research primitive exists in `dynamic_exit_shadow.py`, and a disconnected futures-only depth parsing core in `orderbook_flow_shadow.py`, but neither is **deployed to the foreground monitor or active paper ledger**. There is still no persistent adaptive research service or validated live futures level2 subscription. See [DYNAMIC_RISK_RESEARCH.md](DYNAMIC_RISK_RESEARCH.md). **The current open short's original stop/target are NOT auto-adjusted**.

**Crucial interpretation:** timestamps in the simulator are **15-minute candle starts**, NOT actual intrabar execution timestamps. Entry/exit and stops are bar-based estimates, not Coinbase orders. No actual margin deposit, leverage, maintenance/liquidation risk, financing/funding cash postings, order book execution, or guaranteed protective stop has been verified. The initial 9.82% ratio is *not actual exchange leverage*. One profitable trade is **not** sufficient evidence of an edge; the 100% paper win rate is simply 1 winner out of 1 closed trade.

## 3. Existing reliability and research capabilities

- `ELMS-Check.cmd` / `scripts/validate_research.ps1`: one-click, user-controlled, **bounded** local validation and fast-forward pull, unit tests, real read-only market/funding scans, paper health and readiness. **Stop monitor before check** to avoid conflicting locks. Windows PowerShell file logging was previously corrected and stress-tested.
- `ELMS-Status.cmd`: status from saved data with no monitor shutdown, Git pull, Coinbase network access or order privileges. Includes observed vs current-code FLAT/WATCH totals, funding hours, model alignment diagnostics and paper P&L.
- `ELMS-Trades.cmd` / `run_paper_trade_review.py`: read-only simulated fill review. Displays real persisted paper intent, entry, exit, stop/target, fees, modeled net returns, effective notional/account ratio, and approximate **candle-start elapsed** holding time. Does not change ledger or infer an exact intrabar fill time.
- `paper_sync.py`, `durable_paper_bridge.py`, `persistent_paper.py`: durable locally hypothetical BTC paper entries/exits. No retroactive unobserved candidate fills, and no unexplained bar gap bridges.
- `shadow_journal.py`, `signal_gate_audit.py`, `observed_trend_gate_diagnostic.py`: actual, deduplicated observed candidate decisions, reasons and timeframe alignment. Historic missing observations remain UNKNOWN.
- `research_fingerprint.py`, `forward_trade_source_eras.py`: model/metric/risk source fingerprint for each new observed signal, frozen at process load, with simulated trades attributed to genuine entry signal code eras rather than silently combined across strategy revisions.
- `final_funding_journal.py`: saves only actually observed finalized funding hours; cannot invent missed hours.
- `market_archive.py`, `market_archive_export.py`: append-only genuine retrieved OHLC, deduplicates known bars, rejects conflicting bar revisions, requires contiguous execution windows and legitimate warmup for offline long-window replay.
- `venue_calendar.py`: the **specifically verified** Dec 31, 2026 Coinbase Derivatives New Year's holiday maintenance closure, no invented recurring trading calendar. Strictly flat and exposure-free paper state can cross its known nontradable bar gap atomically on reopen; unknown gaps HALT.
- `read_only_btc_client.py`: narrow market-read-only SDK facade; this is code hygiene, not a Python security sandbox, so credential privileges still must be genuinely restricted.
- `execution_failure_drill.py`: **pure offline simulation** of duplicate order identity, uncertain acknowledgments, partial fills and recovery; **NOT a real Coinbase execution adapter**.
- `historical_backtest.py`, `temporal_performance.py`, `strategy_robustness.py`, `research_model_comparison.py`: offline fixed-parameter historical hypothetical research, with modeled fee/slippage scenarios; no genuine untouched OOS validation or live trade authority.
- `run_research_readiness.py`, `research_maturity.py`: conservative sampling quality checks, current-code evidence, never a real-order authorization gate. The `CLOSE_WITHIN_GRACE` period should not be falsely treated as overdue.
- `paper_heartbeat.py`: the staleness reader has been adjusted for a 5-minute monitor cadence. This is NOT proof that the process is alive.

All local `runtime/` files, `.venv/`, API credentials and exchange/account secrets are gitignored and must **stay local**. Do not commit live balances, raw private account data or key files to source control. All historical stats in this handoff are manually supplied and can become stale.

## 4. Decisions that must remain unchanged absent new evidence

1. **No Coinbase live orders or API order submission.** No exchange futures execution adapter has been approved or enabled, and the read-only account risk diagnostic previously returned `BLOCKED_INSUFFICIENT_OR_UNKNOWN`.
2. The current original strategy and fixed risk parameters are kept unchanged during initial forward collection; do not optimize on just one profitable short or treat 11 recurring short WATCH decisions as 11 independent wins.
3. No unobserved candle, funding hour, trade, recovery or close is synthesized. Unexpected exchange gaps fail closed; verified calendar closure exceptions are narrow and explicit.
4. No account resets or deletions of `runtime/paper_account.sqlite`, `runtime/shadow_decisions.json`, `runtime/btc_final_funding.json`, `runtime/btc_market_archive.sqlite` or lock files as a shortcut.
5. New features should be **offline/read-only** and separately tested on Linux and Windows. Do not interrupt a healthy existing foreground monitor just to deploy an analysis/reporting-only update.
6. Keep the development PR **draft**, no main-branch merger/live-trading inference until reviewed. GitHub CI success does not substitute for a user's local Windows/Coinbase connectivity test.

## 5. Preliminary sample gates and actual safety blockers

**Research collection targets (not proof of profitability):** 200 actually observed same-code 15m decisions, at least 8 consecutive current-code observations, 30 actually completed **same-code** forward hypothetical paper trades, 24 distinct actually observed finalized funding hours, good candle coverage and no unreconciled open paper position. The owner already passed the hours and continuity targets in the last snapshot, but not decision/trade counts.

Even reaching 30 closed trades would be insufficient by itself for a statistically credible net-of-cost profit claim, particularly for a 24/7 leveraged futures market. Multiple regimes, independent holdouts and prospective OOS periods, audited actual margin/liquidation mechanics, adverse gap/fee/market-impact stress, funding **cash settlement** modeling and robust exchange execution/protective stop/position reconciliation need independent validation.

**Unverified future execution dependencies:** New York/retail Coinbase futures account eligibility for the exact product, explicit retail trade-enabled API compatibility, venue contract/lot/tick/stop/reduce-only order semantics, initial+maintenance margin and liquidation buffers, fallback protective exits and order/fill reconciliation after disconnections. Never substitute a generic Coinbase SDK's availability for confirmation of these contract/account-specific permissions.

## 6. Priority roadmap

**Now, without touching the running process:**
- [x] Implement standalone, disconnected BTC dynamic risk/exit shadow rule engine and deterministic tests (research-only, no active integration).
- [x] Implement offline Coinbase Advanced Trade level2 snapshot/update parser with product-isolation, connection-wide sequence integrity and stale/crossed book refusal (`orderbook_flow_shadow.py`); no live connection yet.
- [x] Integrate distinct, forward-only, restart-idempotent adaptive and same-start fixed-control SQLite research accounts without altering the original fixed-stop account; they are not yet LOCAL activated until Windows check/restart.
- [x] Implement a separate public-contract-specific WebSocket stream with strict level2 sequencing/freshness, public executed flow and separate read-only risk summaries, auto-reconnect and append-only sampled public telemetry.
- [ ] Verify actual live `BIP-20DEC30-CDE` futures level2 and market-trades support in first owner-run `ELMS-OrderFlow.cmd` window. Never substitute spot BTC-USD. If unsupported, record UNVERIFIED and investigate an official futures-specific alternative.
- [x] Paper fill-level trade review, with direction, candles, stop/target, fees, notional, modeled returns and limitations.
- [x] Correct heartbeat default to reflect 5-minute research scans.
- [x] Persist a canonical cross-chat development handoff with the last owner-provided results, active branch and local-vs-repo boundary.
- [ ] Harden simulated execution failure drills further with explicit restart/idempotency tests; no real trade APIs.
- [ ] Improve observed regime/outcome metrics by **source code era**, without loosening or hindsight-retuning rules.
- [ ] Add independent cost/funding sensitivity over sufficient genuinely saved paper trade samples; do not invent funding cash settlement.

**After sufficiently large unmodified forward sample:** evaluate missed signals, signal precision, paper fee/funding stress, drawdowns, holding period, different BTC conditions, independent validation periods and reasons for each FLAT/WATCH candidate.

**Only after operator review and independently verified account eligibility:** revisit a separate guarded experimental real-order architecture. No automatic promotion from this project phase.

## 7. Safe new-chat handoff checklist

In a new chat, say: **"Continue ELMS AI Crypto Trader from `leranben-yfb/AI-Crypto-Trader`, branch `feature/coinbase-readonly-foundation`. Read `docs/CURRENT_PROJECT_STATE.md`, `docs/DYNAMIC_RISK_RESEARCH.md`, `docs/LIVE_FUTURES_ORDERFLOW.md`, and the open draft PR #1. Keep Coinbase orders disabled, do not touch the Windows monitor except at operator-controlled restart, inspect latest GitHub Actions, and continue testing the paired dynamic-vs-static new forward cycle; order-book stream support remains unverified."**

The new assistant should fetch this document AND current source files using GitHub tools, inspect latest CI and changed branch files, and not assume the manually reported 168 decisions / 1 closed paper short and second OPEN paper short are still current. Ask for a fresh status only when necessary for a specific local-runtime inference. Never request private keys or ask the owner to publish `runtime/` files to GitHub.

An intentional Windows update procedure is: safely stop the single foreground monitor with Ctrl+C; run the existing `ELMS-Check.cmd` (fast-forward pull + bounded tests and read-only collection); confirm local success; then launch `ELMS-Monitor.cmd`. Avoid parallel monitor/check sessions. `ELMS-Status.cmd` and `ELMS-Trades.cmd` inspect locally without altering the running process.

**The goal remains a trustworthy standalone BTC trading system. The current achievement is research infrastructure and one small positive simulated short, NOT a proven profitable automated futures strategy.**
