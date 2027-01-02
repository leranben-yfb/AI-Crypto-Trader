# Adaptive BTC risk management — staged research plan

**Updated January 2, 2027:** The isolated stop engine in `dynamic_exit_shadow.py` is now integrated into a **separate forward-only adaptive paper account** via `adaptive_forward_paper.py` and the Windows launchers' explicit `--adaptive-shadow` option. It starts FLAT from the first local genuine 15m activation checkpoint, alongside a new same-start fixed-stop control, while preserving the historical original fixed-stop account. **The user must still stop/check/restart on Windows to begin the actual local trial.** No real orders, live WebSocket order book, exchange protective stops or authenticated trading are enabled. See [ADAPTIVE_FORWARD_CYCLE.md](ADAPTIVE_FORWARD_CYCLE.md).

## Operator intent and why this is staged

The owner wants ELMS to continuously monitor a BTC futures position, assess the changing risk and dynamically adjust protective exits when justified, potentially drawing on order-book depth, order flow and market microstructure. This should be a core long-term feature. But the original fixed-stop bot has only **one previously completed forward hypothetical short** in the last locally reported evidence. Promising videos showing AI bots with extremely high profits are not independently verified performance evidence. An LLM may help with research and diagnostics, but cannot guarantee market prediction, fill quality or profitable leverage.

There are *two different update frequencies*:

- **Every new completed 15m candle** in the currently implemented research monitor: evaluate confirmed trend, high/low touched against an existing hypothetical stop/target, and any adaptive stop proposal. The actual loop polls every ~300 seconds, and a newly closed candle is only useful once the venue publishes it.
- **Order-book/tape stream (future):** potentially sub-second snapshots/changes through Coinbase's **public Advanced Trade level2, market_trades and heartbeats WebSocket channels**. The exchange's documentation describes these channels, but **support, exact product ID mapping and market-data eligibility for the owner's US futures contract `BIP-20DEC30-CDE` have NOT been validated**. Spot BTC-USD liquidity is NOT a substitute for the same listed futures order book, nor proof of liquidity at the futures fill prices.

Coinbase Advanced Trade official documentation: https://docs.cdp.coinbase.com/coinbase-app/advanced-trade-apis/guides/websocket and https://docs.cdp.coinbase.com/coinbase-app/advanced-trade-apis/guides/futures . These are US futures resources; Coinbase's *Global Derivatives* separate platform and native trailing order features MUST NOT be silently mistaken for this US futures product.

## Implemented research safety invariants

`DynamicExitShadow` accepts an **existing modeled entry and stop/target**, with no trading adapter or local account writer.

1. It rejects a missing, repeated or out-of-order 15m candle. It never invents a candle across unexplained gaps, never backfills observed time or order book liquidity, and refuses a malformed OHLC.
2. On each **completed candle**, it first tests the **previously effective** stop and target. If both are inside that candle, assume the **STOP** hit first; if the market opens beyond the stop, fill at the *worse* open and apply modeled closing slippage. No retroactive adjustment.
3. If still open, it records maximum favorable excursion relative to original entry-to-stop risk, **R**. A provisional *price* break-even stop can be proposed at or above **+1R**. This is not net break-even after modeled fees.
4. A provisional 2× ATR trailing stop can begin after **+1.5R**. It is computed using the candle's **end-state**, and becomes effective only at the START OF THE NEXT 15m BAR. The ATR value must be point-in-time observable, not computed with later future candles. These thresholds are unvalidated hypotheses.
5. Stops may **tighten only**, never widen. Targets stay as originally proposed in this initial experiment. Trend contradictions in 15m/1h produce a **risk warning**, not an automatic untested early liquidation.
6. No added contracts, leverage increases, simulated retroactive exits, funding cash assumptions or live order permissions. The source model/risk fingerprint, currently running strategy, existing local paper SQLite and saved results remain unchanged.

**Important caveats:** The integrated forward paper test does **not yet prove continuous intrabar management**; it does not include a 24/7 stream adapter, full order-book reconstruction, verified futures trade flow, exchange stop replacement/reconciliation, gap-risk liquidation control or proof of positive trading expectancy.

## Disconnected futures order-book research core (January 2, 2027)

The repository now also includes `orderbook_flow_shadow.py` and offline tests in `tests/test_orderbook_flow_shadow.py`. This **does not connect to a WebSocket**, and therefore **does not monitor a live book**; it consumes only injected Advanced Trade `l2_data` envelopes. It explicitly refuses spot `BTC-USD` as a substitute for the configured BTC US futures contract. An actual market-data subscription/contract mapping has not yet been validated.

The parser handles snapshot and absolute level-size updates, tracks **connection-wide** sequencing across heartbeats/other envelopes (not falsely treating other channel messages as dropped updates), invalidates on a genuine sequence gap, refuses updates before a fresh snapshot, rejects crossed/empty/malformed books, and reports age/freshness, spread and top-N quantity imbalance. Stale, missing, malformed, or unsynchronized data return UNKNOWN or raise; no fake depth signal or action is produced. Order-book imbalance does not equal signed executed trade flow, and apparent resting liquidity can vanish immediately. This is an engineering prerequisite, not evidence of a predictive edge.

## Next milestones before active adaptation

1. **Implemented:** Persistent independent matched adaptive and fixed-control accounts with forward-only genuine entry observations, no retrospective fills, at-most-once per candle, source-era metadata, policy code hash and atomic SQLite restart continuity. The local Windows restart/first-run integration still needs user confirmation.
2. **Fair chronological A/B:** compare original fixed stop/target vs prospective break-even, ATR trailing and a future hybrid. Count *net* closed returns after both entry/exit modeled fees and gap slippage, drawdowns, exit distribution, premature exits and temporal samples. No hindsight optimization and no erased old-source trade history.
3. **Public futures market-depth validation:** verify Coinbase's exact US futures contract on public level2/market_trades WebSocket; connect the already isolated snapshot/update, reconnect invalidation, staleness, spread and imbalance logic to a supervised **read-only live stream**. Add aggressor and traded-notional analysis only when valid contemporaneous product-matched trade data are available. When data is missing or stale, mark UNKNOWN and fail closed; never use BTC-USD spot order book to drive futures trades without an explicit and validated separate cross-market hypothesis.
4. **Protective-risk safety layer:** research the exact account-specific futures order permissions, margin, maintenance/liquidation, order types, stop/reduce-only semantics, restart reconciliation, unknown ack/partial fills, cash funding settlement, and what happens if network or PC dies. Local simulated trailing stops have no protection while offline.
5. **Promote only after sufficient unaltered forward sample, stress tests and explicit operator review.** Original live exchange order placement remains DISABLED.

## Future new chat

Read this file alongside [CURRENT_PROJECT_STATE.md](CURRENT_PROJECT_STATE.md) and the current draft GitHub PR #1. Then inspect tests and latest CI; first verify that the owner-controlled Windows local adaptive test cycle has successfully activated, then continue validating new prospective dynamic-vs-fixed paper evidence. Never modify the original `paper_simulator.py`, `persistent_paper.py`, or model to force a trade. Retain the existing monitor's current evidence series.
