# One-click Windows ELMS research validation

The owner verified **207/207 tests passed** and the combined two-cycle read-only Coinbase paper+funding monitor completed successfully on December 31, 2026. One run processed three new completed 15m candles, later scan processed zero, retained hypothetical $10,000 equity, and observed only FLAT signals. Paper heartbeat STOPPED cleanly and local candle watermark was UP_TO_DATE. Real orders: none.

## Avoid repeating commands

A helper has been added to the project:
- `ELMS-Check.cmd` is a double-click Windows launcher.
- `scripts/validate_research.ps1` executes, in sequence: safe `git pull --ff-only` (on the existing feature branch only), Python unit tests, two bounded read-only combined research scans, and the offline local paper-health report.
- A dated full log is saved under `runtime/validation/check_YYYYMMDD_HHMMSS.txt`, and a convenient latest copy at `runtime/validation_latest.txt`. These are ignored local runtime files, not uploaded to GitHub by the helper.
- It refuses an unexpected branch and stops if pull, tests, API research, or health checks fail. It does **not** reset the database, create a task, run unattended, grant Coinbase order privileges, push logs to GitHub, or automatically delete data.

### One-time setup

Because the launcher was **just added** to GitHub, first open PowerShell in the repository and run ONE command:

```powershell
git pull --ff-only origin feature/coinbase-readonly-foundation
```

Thereafter **double-click `ELMS-Check.cmd`** on the Desktop repository folder to run the local check, or use this single PowerShell command from the repository root:

```powershell
.\ELMS-Check.cmd
```

The launcher keeps the window open so you can see a failure. It assumes the existing view-only credential at `%USERPROFILE%\Desktop\CBONE\cdp_api_key.json`, your existing `.venv`, and the repository on the feature branch.

To check only GitHub updates and tests, without calling Coinbase or accessing its local paper runtime:

```powershell
.\ELMS-Check.cmd -TestsOnly
```

To run ONE bounded combined research scan rather than two:

```powershell
.\ELMS-Check.cmd -Cycles 1
```

Stop other shadow, paper or funding foreground monitors **before** starting this combined research check. The tool will reject conflicts with active foreground locks, but standalone one-shot writers may not share the runner locks.

## What ChatGPT can run independently

The connected GitHub integration can commit code, inspect repository files, view GitHub Actions test results, and update the draft PR. These actions do **not** require you to paste your unit-test results each time.

ChatGPT in this chat **cannot directly run PowerShell on your Windows PC**, inspect the local SQLite ledger, access the private CDP key path, install a Windows service, or independently download `runtime/validation_latest.txt`. A local check is still needed when validating actual Windows/SDK behavior. If something fails, you may upload just the saved local report. **Never upload the CDP private key or any account-sensitive files.**

## Safety and verification

The existing account has `trade_authorized=false`; read-only observations and hypothetical positions are NOT live trades. Keep all local trading/funding state intact.

The launcher is source-checked with four static unit tests, but the PowerShell script itself is **not executed on Windows by GitHub's standard Python CI**. Validate the launcher once on your Windows PC before relying on it; report failures without private secrets.
