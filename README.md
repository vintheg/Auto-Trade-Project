# Alpaca reinforcement learning research

The [research dashboard](https://tradeydash.streamlit.app) compares long-or-flat strategies with four baselines on historical five-minute Alpaca IEX data for SPY, QQQ, IWM, AAPL and MSFT. Each simulated portfolio starts with $10,000. The Gymnasium trainer and independent Backtrader evaluator model spread, slippage and proportional fees.

## Research dashboard

Run `streamlit run dashboard/app.py` after installing `requirements.txt`. The app reads the bundled research outputs. Use Research overview for window-level returns and seed variation, Historical replay for equity, drawdown, positions and fills, OPS for daily dollar P&L by strategy, Training for rewards and loss, and Data & protocol for coverage and assumptions.

## Reproduce a study

Install `requirements-rl.txt` for the downloader, Gymnasium, Stable-Baselines3 and Backtrader. The [research protocol](docs/RL_RESEARCH.md) includes data access, training, selection and evaluation commands. Models and the raw data cache stay local. Rebuild each dashboard bundle with `python -m rl_research.publish_results RUN_DIRECTORY dashboard/studies/STUDY_NAME`.

The app serves historical evidence. Paper trading requires a separate approval and a forward-run ledger.
