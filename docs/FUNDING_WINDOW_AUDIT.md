# Finalized BTC futures funding coverage research

## December 31, 2026 — user-verified foundation

The owner confirmed **184/184 Windows tests passed** and ran the read-only finalized funding collector twice. First run recorded one unique final venue observation:
- CDE product `BIP-20DEC30-CDE`, finalized source hour **2026-12-31 18:00 UTC**;
- signed rate **0.000018** (fraction), first actually observed at **18:37:45 UTC**;
- second collector call returned **ALREADY_RECORDED**, with 1 unique hourly observation and 0 duplicate entries.

This is **one** completed hour, not a history series. A source hour that has not been observed must never be assumed to share its neighbor's rate.

## New strict offline funding-window audit

`funding_window_audit.py` reconstructs the *complete final-rate coverage* for a historical UTC interval. It requires every hourly funding source timestamp in **(start, end]**, with both boundaries aligned to complete UTC hours and a maximum 168-hour window. The module returns the explicit list of missing source hours.

- If **any** required hour is missing, the report returns `INCOMPLETE_UNKNOWN_FUNDING` and `retrospective_signed_funding_cost_usd: null`. It never substitutes zero, interpolates or repeats the last known rate.
- If **all** required hours were actually observed, the report returns a **hypothetical retrospective funding cost** based on signed rates and a *fixed user-provided reference BTC price*, contract multiplier and side. This is not a validated Coinbase funding settlement calculation. Actual notional, billing timestamps, fees, and account debits/credits can differ.
- Source collection time is recorded separately from the finalized funding hour. These old final observations must never be used for live or historical signal generation prior to their actual observation timestamp.

We strengthened `final_funding_journal.read_history` to reject non-finite saved values, contradictory stored gap counts, misaligned hours, and impossible source/observation times rather than treating corrupt data as valid.

### Offline validation

```powershell
git pull origin feature/coinbase-readonly-foundation
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe run_funding_window_audit.py --start "2026-12-31T17:00:00Z" --end "2026-12-31T18:00:00Z" --side LONG --contracts 1 --reference-price 50000
```

The final CLI uses the user's existing `runtime/btc_final_funding.json`. The known final rate for 18:00 UTC is expected to produce an **illustrative one-hour funding cost of $0.009** on a fixed $500 notional if the local journal contains that hour; it is NOT a customer-specific cash transaction. A longer 16:00-to-18:00 interval will report UNKNOWN because the 17:00 final funding rate was never observed, rather than pretending funding can be calculated.

**192 tests expected**: 184 Windows-verified + 8 new audit tests. GitHub Actions/Windows validation pending.

## Boundaries

The journal and analyzer do not place Coinbase orders, access trading credentials, read account balances, or modify the SQLite paper account. No actual live futures trades or capital are needed. Further realism requires a continuously sampled, defensible funding history plus a proper exchange cash-settlement and varying notional model. Actual strategy edge remains unproven.
