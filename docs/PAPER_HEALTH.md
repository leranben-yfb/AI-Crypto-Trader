# Local read-only paper health inspection

## Verified baseline — December 31, 2026

The owner reported **125/125 unit tests passed** on Windows. A supervised 3-cycle paper monitor completed safely with a read-only Coinbase CDP key:

- Scan 1: observed `FLAT` and recorded the latest 15m research result; **one new completed candle** advanced the same SQLite paper account.
- Scans 2 and 3: `ALREADY_RECORDED FLAT`; **zero new candles** or fills.
- Each scan displayed the same **$10,000 hypothetical paper balance**, zero open positions and zero closed trades.
- The monitor shut down after its third successful scan and reported **no Coinbase orders submitted**.

This is correct validation of a small research/paper pipeline, not evidence of a profitable trading strategy.

## New offline inspection command

A separate `run_paper_health.py` command opens the existing local SQLite ledger strictly **read-only**, alongside the saved shadow journal. It reports the last processed 15-minute candle, its wall-clock age, hypothetical equity/open paper position, pending paper eligibility, event counts, number of observed FLAT/WATCH signals and missing observation periods. If the saved candle age exceeds two 15-minute intervals it reports `STALE_CANDLES`, never a false live-trading healthy status.

Run from the Windows repository root:

```powershell
git pull origin feature/coinbase-readonly-foundation
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe run_paper_health.py
```

The expected test count is now **130** (125 Windows-verified plus five new health tests), pending Windows validation. The inspection does **not** contact Coinbase, alter the paper database, access the private CDP key, claim a monitor is running or grant trade authority. The output is a current view of the last saved local state only. It is normal to see `STALE_CANDLES` after stopping the foreground monitor.

Never delete `runtime/paper_account.sqlite` as a shortcut for a stale or missing-candle warning. Preserve the source data and investigate the gap; paper state is only a hypothetical model of BTC futures, with funding, liquidation, actual exchange charges and realistic execution still unmodeled.
