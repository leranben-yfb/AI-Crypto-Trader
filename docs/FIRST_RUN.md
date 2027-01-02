# Coinbase read-only first-run milestone

This repository is not yet a live trading bot. This milestone verifies SDK installation, basic market-data access, and (with your own API key) access to the U.S. derivatives account endpoints. **No order placement is implemented or permitted.**

## Windows 11 / PowerShell

1. Install Python 3.12 if not already available.
2. Open PowerShell in the cloned repository:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe coinbase_probe.py
```

The public command should return a BTC-USD spot reference. Spot market data is only a connectivity test; it is **not** evidence that a futures contract is tradable.

## Private futures account verification

First verify in Coinbase Advanced that the **Derivatives** section is available and your personal account is approved for U.S. BTC futures. Product access depends on eligibility, region, and approved permissions.

Create a Coinbase Developer Platform API key with read/view access only for this diagnostic. Follow Coinbase's official API-key instructions. Keep the JSON key file **outside this public GitHub repository**, e.g. in your own protected Windows user folder. Do not give the file to ChatGPT or paste any API secrets into chat.

```powershell
.\.venv\Scripts\python.exe coinbase_probe.py --key-file "C:\\Users\\YOUR_USER\\Secure\\cdp-api-key.json"
```

The diagnostic uses **GET** methods to inspect futures balance endpoint availability, open-position count, and BTC futures catalog candidates without exposing balances or account identifiers. If it fails, the SDK, key permission, account approval, or network may be the issue. Do not assume that a successful read proves order-entry permissions.

## Conditions before live trading

- Identify the **exact** approved U.S. BTC contract, multiplier, quantity increment, sessions/maintenance window, fee/funding mechanism, margin requirements, and protective order behavior.
- Verify permissions and carefully test order preview/sandbox functionality; distinguish it from actual live order authority.
- Implement broker reconciliation, stale-data guards, durable order identity, stop protection, daily-loss latch, emergency close, crash recovery, and backtest / paper gates.
- Add the minimal PySide6 GUI only after core connectivity, risk, and execution boundaries have tests.
- Never enable live leveraged futures trading just because the SDK call succeeds.

Official references:
- https://docs.cdp.coinbase.com/coinbase-app/advanced-trade-apis/guides/futures
- https://coinbase.github.io/coinbase-advanced-py/coinbase.rest.html
- https://help.coinbase.com/en/coinbase/derivatives/us-derivatives-sign-up
