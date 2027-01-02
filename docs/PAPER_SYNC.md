# Read-only Coinbase → persistent local paper-account sync

## Validated before this change (December 31, 2026)

Owner successfully ran **112/112 Windows tests**. First offline `run_persistent_paper.py` invocation processed **479** completed BTC 15m candles, leaving hypothetical paper equity at $10,000, zero positions and zero trades. A repeat against the SAME source data processed **zero** additional candles. The journal contains one older FLAT entry without an observation timestamp and one newer FLAT entry whose observation falls *after* the locally saved candle window (`not_yet_observed: 1`). This is expected: the bot did not invent an earlier fill or signal.

## New read-only one-shot catch-up

`run_paper_sync_once.py` combines the existing modules in sequence:

1. Fetch the latest 15m/1h/4h/daily market snapshot using the already-configured **read-only Coinbase credential**.
2. Record the observed FLAT/WATCH research outcome in the durable shadow journal, including the actual observation timestamp.
3. Fetch completed historical candles using read-only Coinbase REST calls.
4. Checkpoint the fetched candles to `runtime/paper_sync_latest_history.json`.
5. Catch up the existing `runtime/paper_account.sqlite` **without resetting the account**, using only eligible candles and real observation times. Each processed candle and hypothetical fill is transactionally persisted.

A separate file lock blocks concurrent one-shot sync invocations. Never run it while `run_shadow_service.py` or another paper sync is using the same journal; their separate journal and account locks do not provide a single process-wide lock across those programs. A data gap, malformed market candle, or inconsistent ledger fails closed. If market retrieval fails, the ledger is untouched. An already-recorded candle is idempotently skipped.

**Windows one-shot test:**

```powershell
git pull origin feature/coinbase-readonly-foundation
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe run_paper_sync_once.py --key-file "C:\Users\leran\Desktop\CBONE\cdp_api_key.json" --days 2 --equity 10000
```

Run the final command **once**, inspect the result, and do NOT delete `runtime/paper_account.sqlite`. It should process only newly completed candles since the previous durable watermark, update the same SQLite account and report paper positions accurately. With only FLAT candidates, zero paper trades remain correct.

The one-shot sync does not schedule background execution. For later forward testing, deliberately rerun it after additional 15-minute candles close; a later supervised polling service will require failure recovery, race-condition hardening, persistent market-data cache, exchange session validation and protective stop simulations. **No Coinbase orders can be placed.**

The new 5 synthetic tests in `tests/test_paper_sync.py` bring the expected total to **117**; Windows validation is pending. The read-only key stays outside the repo and the Coinbase account can remain unfunded.

## Important constraints

- An experimental persistent paper P&L is not evidence of a trading edge. The initial five-day backtest was negative.
- Hypothetical entries/exits use closed-candle approximations, not executable exchange quotes.
- Actual Coinbase futures funding, margin, liquidation and complete costs are not modeled.
- Do not run the persistent ledger on multiple machines against an unsynchronized copy. SQLite cannot reconcile independent paper accounts across computers.
- If the local data lacks the next required candle, do not reset the ledger or fabricate the missing bar. Investigate data quality first.

## First real Windows sync — December 31

Owner confirmed **117/117 tests passed** and executed `run_paper_sync_once.py` with the same read-only Coinbase CDP credential. The operation recorded a new **FLAT** research scan for **2026-12-31 17:45 UTC**, processed **2 new completed 15-minute candles** into the existing SQLite database, and preserved hypothetical paper equity at **$10,000** with **0 orders, 0 paper fills and no position**. The resulting latest processed bar start was `1798738200`. The report counted **2 observed signals awaiting later candle openings**; that does not mean two pending paper orders. No candidate was long or short.

### Improved recovery integrity after the successful sync

`durable_paper_bridge.py` now checks the entire **unprocessed** candle slice for missing bars *before modifying any ledger state*, but will no longer refuse a safe catch-up merely because a historical gap exists in data older than the already-persisted watermark. It also rejects market-history files whose latest candle is strictly older than that watermark. This avoids both a false permanent outage and a stale-data false success. Three new regression tests verify these cases.

**120 tests are now expected**, pending Windows verification and GitHub CI. Use:

```powershell
git pull origin feature/coinbase-readonly-foundation
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Keep the existing `runtime/paper_account.sqlite` database. A zero-position result and FLAT-only observations are the correct safe outcome; do not create artificial WATCH signals to generate apparent trades.
