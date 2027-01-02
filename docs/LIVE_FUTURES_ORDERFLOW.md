# ELMS BTC real-time public futures order-book & trade-flow monitoring

**Status: implementation committed January 2, 2027; awaiting FIRST real Coinbase futures stream verification on the owner's Windows machine.** No remotely fetched or simulated BTC-USD spot book qualifies. **This feature NEVER places real orders or automatically moves a Coinbase or simulated stop.** It is a fast, continuously updated same-contract **risk telemetry** feed operating alongside the existing forward adaptive candle-based paper model.

Coinbase's official Advanced Trade WebSocket documentation lists public `level2`, `market_trades`, and `heartbeats` channels at `wss://advanced-trade-ws.coinbase.com`. However, **we have not confirmed that this public channel supplies a level2 snapshot and trade updates for the exact US BTC futures product `BIP-20DEC30-CDE`**. An authenticated market-candle REST request succeeding does NOT prove WebSocket order-book eligibility. This collector deliberately **rejects spot BTC-USD replacement** and will report unavailable/unsupported/stale rather than use misleading data.

Official source: https://docs.cdp.coinbase.com/coinbase-app/advanced-trade-apis/guides/websocket and US derivatives https://docs.cdp.coinbase.com/coinbase-app/advanced-trade-apis/guides/futures .

## Independent same-contract REST depth confirmation (January 2, 2027)

A read-only Coinbase market-data lookup returned a **genuine 5-level order book for `BIP-20DEC30-CDE`** at **2027-01-02 14:22:04.442 UTC**; the public market quote showed best bid **$46,610** / ask **$46,630**. The product metadata independently identified the instrument as **US FUTURE**, `BTC Perp` / `nano BTC Perp Futures`, with **0.01 BTC per contract**, price increment **$5**, venue **CDE**, and an open session at the lookup time. This is evidence that **REST product-specific futures market depth is available**, NOT evidence that Coinbase's public **Advanced Trade WebSocket** returns the same product's `l2_data` or `market_trades` channels. The second must still be verified directly from the owner's local WebSocket trial; no spot substitution, automatic market-impact claim or live-order authority follows from REST book visibility.

## How to start the FIRST real-time stream

The existing `ELMS-Monitor.cmd` remains running, using completed 15-minute BTC futures bars for dynamic simulated stops. The streaming collector is **a second supervised foreground window** and does not claim monitor/paper ownership locks. This avoids accidentally stopping or modifying the productive existing collector.

1. During an intentional update (not while `ELMS-Check.cmd` is running alongside the monitor), stop the original monitor, run the usual `ELMS-Check.cmd` fast-forward pull and local validation, confirm SUCCESS, and restart `ELMS-Monitor.cmd`. The new source and launcher will now exist in the Windows directory.
2. Double-click **`ELMS-OrderFlow.cmd`** in the same directory to start the second continuously running public WebSocket process. It uses **no Coinbase key, authenticated feed, order endpoint, paper writer, or new live leverage**. If the public `websocket-client` dependency is absent, the launcher installs *only* that dependency into the existing virtual environment.
3. In a separate window double-click **`ELMS-OrderFlow-Status.cmd`** (or the existing updated `ELMS-Status.cmd`). A verified stream must show `FRESH_VERIFIED_FUTURES_BOOK_RESEARCH_ONLY`, a fresh local report, and a market-data snapshot **explicitly labeled `BIP-20DEC30-CDE`**. If it reports `UNVERIFIED_OR_STALE_LIVE_FUTURES_FEED`, `NO_TRUSTED_LIVE_FUTURES_DEPTH`, `UNVERIFIED_CONTRACT_FEED`, `FUTURES_SNAPSHOT_NOT_AVAILABLE`, or other failure, there is **NO usable US futures book yet**. Do not infer it from having a connected TCP/WebSocket session.
4. Leave both Windows windows open while using them. Ctrl+C stops only the public order-flow window; it does not stop `ELMS-Monitor.cmd`. All stream data is local and ignored by Git in `runtime/futures_flow_status.json`.

### First-time limited probe (optional)

Instead of leaving it running, execute from PowerShell while the 15m bot operates normally:

```powershell
.\.venv\Scripts\python.exe run_live_futures_flow.py --max-sessions 1 --max-messages 100
.\.venv\Scripts\python.exe run_orderflow_status.py
```

A bounded probe is still a genuine public network connection; it subscribes only to contract-specific public market data and stops after 100 received messages or the failed 25-second initial snapshot window. An unverified product or a closed connection never triggers any trade.

## What is streamed and checked

- **Futures-specific depth:** The `ShadowLevel2Book` reconstruction tracks full snapshots and absolute quantity changes per bid/ask price level; refuses missing/crossed books, malformed numbers, negative quantities, and unexpected BTC-USD or any product other than `BIP-20DEC30-CDE`.
- **Connection-wide sequence integrity:** Every received public message on the single socket is sequence-checked, including heartbeats and trade-channel messages; gaps invalidate both book and flow, require a fresh connection/snapshot, and cannot be patched with invented updates.
- **Book age:** Freshness is independently checked against event timestamps, not just the latest network packet; heartbeats do not make stale quotes fresh. A stale or unavailable book produces no trusted market-depth metrics.
- **Depth metrics:** Best bid/ask, spread in basis points, top-five resting bid/ask quantities, and displayed resting quantity imbalance. These are descriptions of changing liquidity, NOT a prediction; resting size can be spoofed/canceled.
- **Actual public market trades:** The public `market_trades` event's `side` denotes **maker** side. The *aggressor* direction is the opposite. Historical/snapshot trade events are never counted as newly executed live flow. Calculates last-60-second signed trade-quantity balance and a flag for missing updates. **Exact futures volume/contract units are unverified** and intentionally not represented as USD P&L or BTC executed volume.
- **Hypothetical open-position overlays:** Reads `runtime/adaptive_paper_v1.sqlite` **and the original `runtime/paper_account.sqlite`** through separate strictly read-only SQLite inspectors. The stream can therefore flag adverse market depth and aggressive executed flow for the owner's existing original simulated SHORT **even before a new adaptive position exists**. Both are reported as uncalibrated research-only warnings, never permission to move stops, reduce positions or submit orders.
- **Operational privacy:** Public unauthenticated URL ONLY, subscriptions limited to `level2`, `market_trades`, `heartbeats`; no exchange key, trading JWT, private account channel, payload dump, raw trade ID or order methods. The on-disk `runtime/futures_flow_status.json` is a bounded atomic JSON summary. Every reporting interval also appends whitelisted, sanitized PUBLIC market metrics and paper-direction risk *flags only* to `runtime/futures_flow_samples.sqlite` so future studies can audit actual prospective flow observations without reconstructing data. The archive intentionally omits private keys, account balances, raw broker data, order book raw messages and trade IDs. A runtime exception produces a sanitized failure code and invalidates the former book before reconnect.

## January 2, 2027: first local stream trace and verified snapshot evidence

The owner ran the real `ELMS-OrderFlow.cmd` collector and reported `ELMS-OrderFlow-Status.cmd`:

- `UNVERIFIED_OR_STALE_LIVE_FUTURES_FEED`; latest socket state `UNVERIFIED_PUBLIC_FEED_RETRYING`, last local status only 6 seconds old.
- **6 actual public status samples, 3 samples labeled verified futures depth**, suggesting the exact futures-book snapshot was recognized and passed initial parser checks during an earlier connection, but **the live connection subsequently failed**.
- Current best bid, ask, spread and both position-flow risk flags were appropriately suppressed because the live book became invalid.
- Error code `UNVERIFIED_PUBLIC_WS_STREAM_FAILURE` was too generic to determine the actual reason.

In response, the development branch now adds `stream_failure_diagnostics.py` with redacted **error stage, error channel, connection sequence number, error category** and precise safe codes for sequence, stale timestamp, malformed order-book/trades, subscription rejection, socket closure or failure. It does NOT log private data or raw WebSocket payloads. The public `heartbeats` subscribe message has also been brought into alignment with [Coinbase's current official public WebSocket example](https://docs.cdp.coinbase.com/coinbase-app/advanced-trade-apis/guides/websocket), which omits product IDs. Only futures `level2` and `market_trades` retain the strict exact `BIP-20DEC30-CDE` product request.

**Local troubleshooting after the existing foreground research monitor is safely updated:** After one planned Ctrl+C of the first monitor, run `ELMS-Check.cmd` and restart it only on SUCCESS; separately close the old stream window and launch new `ELMS-OrderFlow.cmd` so the newly loaded source is used. Then inspect `ELMS-OrderFlow-Status.cmd` for **Failure stage/channel/sequence** and safe code, and share only those diagnostics. Do not reset/delete `runtime/futures_flow_samples.sqlite` or any paper SQLite database; verified historical samples remain retained.

**No claim yet that the futures feed remains stable.** Even if the initial 3 verified samples represent a legitimate futures book, one transient snapshot does not demonstrate sustained, gap-free, fully supported market-depth and executed-flow streaming.

## Current architectural boundary

The original 5-minute monitor continues managing the independent adaptive paper position using **completed 15-minute candles**, fixed bar-start fill assumptions and next-future-bar stop tightening. The new futures depth/tape collector updates **as actual WebSocket messages arrive**; its public research status is written approximately every 5 seconds or when a state changes. The collector **does not issue paper or live stop moves**, because stream product coverage, quote fidelity, actual futures contract trade sizes, causal latency, account permissions and real exchange stop-replacement guarantees have not been verified. Its local SQLite sample archive is strictly separate from both paper accounts and the existing original Coinbase OHLC/funding journal.

Next engineering stage: after the owner supplies a fresh actual same-product book snapshot confirmation from local `ELMS-OrderFlow-Status.cmd`, use observed stream quality and prospective paper evidence to design **tested, strictly risk-reducing intrabar stop/size actions** under robust idempotency and persistence rules. Any real exchange trading requires separate verified API entitlement, order fill/stop replacement, margin and liquidation handling, independent evaluation across sufficient net-of-cost forward samples, and user approval.

The exact deployed operator code, history and priorities are recorded in [CURRENT_PROJECT_STATE.md](CURRENT_PROJECT_STATE.md), [ADAPTIVE_FORWARD_CYCLE.md](ADAPTIVE_FORWARD_CYCLE.md) and draft PR #1.
