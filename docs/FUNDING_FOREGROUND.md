# Supervised BTC finalized funding collection

## Owner-verified baseline — December 31, 2026

The owner confirmed **192/192 Windows unit tests passed** and ran an offline funding audit for the one known observed finalized hour. The interval `(2026-12-31 17:00 UTC, 18:00 UTC]` contained **one recorded finalized rate**, `0.000018`, and produced an illustrative **$0.009 LONG funding cost** for one 0.01 BTC contract at a fixed $50,000 BTC reference price. This is **not** an actual Coinbase cash debit or prediction of future funding costs.

## New supervised foreground sampler

`run_funding_foreground.py` repeatedly uses the existing read-only `get_product("BIP-20DEC30-CDE")` Coinbase request and the durable hourly final-rate journal. It does **not** place or preview trades, read balances, transfer funds, or modify `runtime/paper_account.sqlite`.

Each cycle prints the latest FINAL source funding hour, final rate, whether it was RECORDED or ALREADY_RECORDED, the total number of unique observed final hours, and any unobserved hourly intervals between recorded source timestamps. It cannot reconstruct rates for missing hours.

- A bounded `--max-cycles` runs a deterministic number of scans and exits by itself.
- A lock held throughout polling, including sleeps, prevents two copies of this foreground sampler from claiming ownership of the same journal; the individual journal also holds its own per-write lock.
- Invalid/failing Coinbase reads, conflicting finalized rate records and corrupted local journals **halt** the process without silent retries or manufactured data.
- On Windows Ctrl+C stops the foreground process. The computer and terminal must remain on; no scheduled task or background service is installed.

### Short Windows smoke test

```powershell
git pull origin feature/coinbase-readonly-foundation
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe run_funding_foreground.py --key-file "C:\Users\leran\Desktop\CBONE\cdp_api_key.json" --interval-seconds 60 --max-cycles 3
```

The expected total is now **199 tests** (192 Windows-verified plus seven new service tests). After a typical three-cycle smoke test the result may show three ALREADY_RECORDED samples from one finalized hour; that is **correct**, not missing data. The total UNIQUE finalized hours should remain 1 until Coinbase publishes a newer final rate.

To collect additional genuine finalized hours in a supervised terminal, run without `--max-cycles` and use a moderate polling interval, e.g. `--interval-seconds 300`. **Do not run the one-shot funding collector simultaneously** because the one-shot does not hold the long-lived runner lock. The ordinary read-only paper sync is separate and may run independently, but polling both creates extra read-only requests.

This is a data-quality milestone, not evidence of a profitable strategy. No exchange funding, trade-enabled credential, orders, or live positions are needed. Continue preserving the existing local `runtime/btc_final_funding.json` and paper SQLite database.
