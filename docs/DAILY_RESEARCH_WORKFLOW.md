# Daily workflow: one-click supervised research

Use the two double-click Windows launchers after the one-time `git pull --ff-only origin feature/coinbase-readonly-foundation` to get them onto the PC.

- **ELMS-Check.cmd:** Pull the feature branch, run all unit tests, run two bounded Coinbase read-only paper+funding research cycles and inspect local paper health. Use this only when validating code or troubleshooting; not continuously.
- **ELMS-Monitor.cmd:** Start an ongoing, *foreground*, read-only research process polling every **300 seconds (5 minutes)**. It updates the **same existing** paper SQLite account and observed final funding rate journal. Keep the terminal open and PC awake; stop with **Ctrl+C**. It never submits live orders. Do not run the other shadow, funding or paper monitors at the same time.

The monitor may keep reporting FLAT. **Do not relax risk gates or manufacture paper fills just to produce trades.** Its purpose is to observe real-time candidate frequency and potential edge. The strategy currently has too little actual forward sample to justify live deployment. Observe normal market conditions and collect samples over multiple weeks before evaluating out-of-sample performance and costs.

Only the GitHub Python CI is executable remotely from the connected repository. ChatGPT cannot run the user's Windows session, see the private SQLite file, or start an unattended Windows scheduled job from this conversation.

**Privacy:** The Coinbase read-only key stays outside GitHub under the user's Windows folder. Neither launcher asks for trade-enabled keys or transfers/funds an account.

**Safety:** The double-click monitor is supervised; do not leave it running while doing system upgrades, or assume a local modeled stop is protected by a real exchange stop. The bot does not have a validated profitable edge or actual live trading capability.
