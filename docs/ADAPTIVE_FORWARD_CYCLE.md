# ELMS Adaptive Forward Test Cycle v1 — operator deployment and research limits

**Updated January 2, 2027.** This is the first **integrated, independent, forward-only adaptive BTC research trial**, not a real futures trading app. It is deliberately activated by `--adaptive-shadow` in the Windows `ELMS-Monitor.cmd` and `ELMS-Check.cmd` local validation workflow. No Coinbase order methods, account-writable key, exchange stops, margin transactions, funding settlement or live order-book connection are enabled.

## What actually changes

The same supervised **read-only** market/funding monitor now operates three independent hypothetical bookkeeping tracks:

1. **Existing original fixed-stop baseline** at `runtime/paper_account.sqlite`: never reset, never altered by the adaptive experiment. The owner may still have the second earlier original-model SHORT open; its fixed stop/target continue as before.
2. **New matched fixed-stop control v1** at `runtime/paired_fixed_control_v1.sqlite`. Starts with a clean new $10,000 **hypothetical** account at the latest genuine already-closed 15m candle when first activated.
3. **New adaptive experiment v1** at `runtime/adaptive_paper_v1.sqlite`. Starts at the **exact same market checkpoint**, empty, with the same hypothetical starting cash and only FUTURE genuinely observed WATCH_LONG/WATCH_SHORT entry candidates. It applies unaltered original entry model/risk sizing. It may tighten its simulated stop based on future completed candle risk evidence.

For both new-cycle accounts, previous observed signals, pending original-paper positions, missing periods and historical winners are NOT migrated or fabricated. Both accounts are separate from the historical original baseline. Equal starting time, genuine entry provenance and identical modeled fees/slippage allow a fairer future **controlled** comparison. Identical candidates can lead to different later positions as their exits diverge; do not treat an unpaired later trade as an apples-to-apples outcome.

## Dynamic model: what is implemented and what is NOT

Each main read-only process scans every **300 seconds** (~5 minutes), requesting the same existing Coinbase historical market data as before, with no additional market or account API calls for the adaptive module. It processes newly closed genuine **15-minute** candles (not streaming intrabar tick data):

- **Risk surveillance:** records actual bar-close 15m ATR14, all-time best favorable excursion in original initial risk units (R), and *point-in-time* 15m/1h trend confirmation status when the necessary contiguous completed bars exist. Reversals generate research flags, **not** automatically invented liquidation.
- **Break-even candidate:** after a favorable +1R excursion, proposes tightening to **entry PRICE** (not true net break-even after both fees); no widening.
- **ATR trail candidate:** after +1.5R, proposes a 2× **15-minute ATR14** trailing stop using already closed candles only. The more protective proposal may tighten the existing hypothetical stop; never increase original risk or move the initial target.
- **Causal fill scheduling:** a newly completed 15m bar must first be evaluated against stops that were already effective when that bar OPENED. A proposed adjustment observed at 12:03 UTC after a 12:00 close can never be applied retroactively to a candle that already opened at 12:00. It becomes eligible only at a **future** whole-15m bar opening, e.g. 12:15 UTC. Every proposal, effective stop, observed risk event, fill, entry and exit is appended in the same SQLite transaction as the account state/watermark; restart reprocessing is idempotent.
- **Fail closed:** unobserved execution gaps, duplicate/out-of-order bars, invalid OHLC, missing exchange data, or a different pinned research policy code revision stop the adaptive research process rather than inventing a fill. Intra-candle stop/target conflicts conservatively choose the stop; gaps use the worse modeled open. Stops are only **local simulated rules** with no protection if the PC is asleep or offline.

**NOT YET IMPLEMENTED:** actual continuously streamed verified contract-specific futures order-book, volume aggressor analysis, sub-second risk measurements, broker-side stop/cancel/replace, dynamic partial exit, leveraged margin buffers or funding cash accounting. The independent `orderbook_flow_shadow.py` remains an **offline** level2 integrity/parser test; public product coverage for the exact US futures `BIP-20DEC30-CDE` has not been verified. Do not call this "live order-flow management". AI model output does not grant execution authority.

## One-time Windows rollout (user must perform locally)

1. Confirm the existing `ELMS-Monitor.cmd` actually is running. After it prints a completed scan, press **Ctrl+C** once to stop it cleanly. Never run `ELMS-Check.cmd` while that monitor is running. The existing paper files must stay untouched.
2. Double-click **`ELMS-Check.cmd`**. It fast-forwards the existing feature branch, runs all tests, then performs bounded read-only Coinbase research validation. The new `--adaptive-shadow` option will **activate both new paper trial accounts** from the most recent genuine completed 15m candle if they do not already exist. It will **not** close or migrate the prior original open short. If the check FAILS, inspect `runtime/validation_latest.txt` and do **not** delete databases or blindly launch duplicate monitors.
3. When the full check reports **SUCCESS**, start **`ELMS-Monitor.cmd`**. It now includes `--adaptive-shadow` by default and will resume the independent adaptive and matched fixed-control accounts automatically. Keep the PC awake and the one supervised monitor window running.
4. Run **`ELMS-Status.cmd`** to inspect independent adaptive cycle status, effective vs *future-proposed* protective stop, same-start fixed-control equity and all-time original baseline. The first newly activated scan should show **no adaptive trades**; genuine entry candidates must arrive only after activation.
5. If a later scan reports `HALTED`, stop all attempts to run duplicate monitors; share the **sanitized** last failure stage/code and local nonsecret status lines. Do not erase `runtime/` or manually edit SQLite/WAL/SHM/lock files.

GitHub CI is **not** a substitute for the local Windows read-only Coinbase integration check. No tool in this chat can stop/restart your foreground Windows monitor, pull local Git into that machine or access your locally held private key.

## January 2, 2027 — immediate entry/exit execution bug fix and safe continuity

After the initial local cycle was activated, the owner reported scans 10–13 healthy, all directional timeframes BEAR, new `WATCH_SHORT`, both new trial accounts still FLAT at $10,000, then `ELMS-Monitor.cmd` HALTED with `AttributeError` and `UNCLASSIFIED_ATTRIBUTEERROR`. The exact **local failed stage** is not yet independently confirmed; it resides in `runtime/research_last_failure.json` and is safe to share without private credentials.

Code inspection exposed a reproducible fault when the simulated BTC short **entered and exited on the same real 15m bar**. The model's paper simulator correctly emits an `ENTRY` plus `EXIT` (STOP or TARGET) before returning; the adaptive bookkeeping mistakenly assumed `sim.position` was still open when reading the ENTRY event. Since that simulator already cleared the position, dereferencing `sim.position.stop` raises `AttributeError`. The patch explicitly pairs that same-bar entry and exit as a COMPLETED round trip, preserving fees, cash, event journal and idempotent restart without inventing a false open position.

The original policy-revision guard initially hashed the whole `adaptive_forward_paper.py` implementation module. Changing the bookkeeping for this bugfix would otherwise reject even the identical unchanged actual risk/stop strategy on restart. The guard now independently fingerprints the actual stop and sizing rules, and recognizes **only the exact known initial January 2 implementation fingerprint** for a one-time **audited, atomic `POLICY_IMPLEMENTATION_PATCH`** event. No unknown policy revision is silently accepted; existing positions, queued protective changes, original activation, fills, initial cash and original baseline are never reset. The test suite covers immediate same-bar STOP/TARGET outcomes for both adaptive and fixed-control accounts, pending stop preservation through the implementation patch, and single-event migration idempotency.

**Recommended controlled recovery:** As the main monitor has HALTED, leave all SQLite/JSON runtime files as-is, stop the independent public order-flow window only if updating both together, then double-click `ELMS-Check.cmd`. It performs a fast-forward pull, Python tests and bounded local read-only Coinbase/paper validation including the safe existing-ledger resume. Start a single `ELMS-Monitor.cmd` only after **SUCCESS**; the two new trial accounts will continue rather than begin again. If anything fails, preserve the runtime directories and share the sanitized failure stage/code plus nonsecret local validation output; **never manually delete sqlite, -wal, -shm or lock files**.

## Measuring whether "dynamic" is better

When both new accounts have completed **multiple genuine prospectively observed** trades, compare net hypothetical gains/losses, maximum adverse/favorable excursion, return on notional, modeled stop types, win/loss distribution, time in market, fees/slippage, drawdown, missing data and market regimes. A trailing stop can cut loss AND prematurely close a winner. The current +$15.22 original baseline simulated winner is prior-cycle history—not a new adaptive performance sample.

Sample goals (200 same-code decisions, 30 completed forward trades and sufficient finalized funding hours) remain **rough quality checkpoints**, never approval for real money. Expect many more trades and independent cost/market-regime validation before claiming a repeatable profit edge.

For continuity, see [CURRENT_PROJECT_STATE.md](CURRENT_PROJECT_STATE.md), [DYNAMIC_RISK_RESEARCH.md](DYNAMIC_RISK_RESEARCH.md), and open draft PR #1.
