# Five-minute Alpaca research

Use the repository virtual environment and run modules from the repository root.

```sh
python3 -m venv .venv
.venv/bin/pip install -r requirements-rl.txt
.venv/bin/python -m unittest discover -s tests
.venv/bin/python -m rl_research.history 2022-01-03 2025-12-31 --feed iex
.venv/bin/python -m rl_research.experiment train artifacts/experiment --history artifacts/history/2022-01-03_2025-12-31_iex
.venv/bin/python -m rl_research.experiment validate artifacts/experiment
.venv/bin/python -m rl_research.experiment test artifacts/experiment
.venv/bin/streamlit run dashboard/app.py
```

The downloader reads APCA_API_KEY_ID and APCA_API_SECRET_KEY from the process environment and only calls the historical data endpoint. The example dates are a research interval. For an existing authorized split-adjusted Alpaca export, append `--export /path/to/bars.csv` to the history command and specify the actual feed. Required columns are symbol,t,o,h,l,c,v. Use offset-aware timestamps for the start of each bar. The loader uses XNYS regular sessions, includes early closes, and skips an entire session when any symbol lacks a scheduled bar. Consult manifest.json for gaps and actual split boundaries. Sparse feeds can leave too few consecutive sessions. The dashboard labels fills by the opening time of the execution bar. Portfolio values are measured at its close.

## Fixed research protocol

Each DQN has six discrete portfolio targets, a whole-share long in one symbol or cash. The equal-weight hold benchmark buys all five at the first executable open. Switches sell before buying on the same open. The end-of-window portfolio is marked at the final close. Open positions incur entry costs and no hypothetical exit cost. Defaults are two basis points total spread, one basis point one-way slippage and one basis point proportional fee. Training accepts --spread-bps, --slippage-bps and --fee-bps. The same settings flow through evaluation.

The first 60%, next 20% and final 20% of scheduled sessions determine training, validation and test boundaries before missing sessions are removed. Training samples eligible starts uniformly with replacement. The default 100,000 steps per seed cover about 128 full-length episodes. Seeds are 11, 29 and 47. DQN uses replay to reuse transitions over the small discrete action set. All agents receive log net-equity change as reward. Model inputs include strategy features, cash and marked position weights.

Each validation window starts with new cash. Baselines and models are evaluated under normal and doubled slippage. For each setting the benchmark with the highest median return over windows is selected. Strategies qualify with positive median paired excess returns under both settings after first taking the median across their seeds in each window. Rank qualifiers by normal-cost excess and freeze at most three. Use the middle-ranked seed by median normal-cost validation return. A shared exclusive test receipt in the history directory prevents reuse through the CLI. Keep the frozen inputs and receipt together. Zero qualifiers leaves the holdout unopened.

The reports contain raw window/seed returns, paired excess over all four baselines, median, quartiles and minimum. Model logs, training episode rewards, checkpoint files, per-fill replay and experiment events live under the run directory. Synthetic workflow checks verify execution plumbing and provide no evidence of market performance. The study uses split-adjusted price returns and excludes dividends and interest.

## Lower-frequency follow-up

Run the fixed 6,000-decision study with the same verified cache, splits, baseline policies, costs and finalist rule.

```sh
.venv/bin/python -m rl_research.short_study artifacts/short-study artifacts/history/2022-01-03_2025-12-31_iex
python3 -m rl_research.publish_results artifacts/short-study dashboard/studies/short
```

The binary policy chooses cash or one eligible security every 13 bars, anchored to the opening bell. Overnight gate can hold SPY from the last decision block through the next session's opening bar. Liquidity migration chooses the largest increase in relative dollar-volume share versus the earlier session average. Auction pressure ranks volume-weighted within-bar closing location since the open. This is an OHLCV proxy, not an auction imbalance feed. Each model trains with three seeds, a 32-by-32 DQN and next-open execution. Sampled ten-session episodes keep the full cost model, including overnight mark changes. Timing is based on the scheduled calendar, including short sessions.

The study pack contains derived results, seed-level training curves and simulated portfolio ledgers. The hosted app reads these results without broker credentials. The historical execution chart plots simulated fill prices. It overlays five-minute closes when the corresponding raw bars are available locally. OPS daily P&L is the change from the prior session's last marked equity, reset to $10,000 at each independent window. Each seed represents a separate portfolio. A future paper adapter can supply the same timestamped equity and fill schema to the chart and P&L functions.

## Three-round selection study

Start from the two highest validation ranks in the lower-frequency study. Each round adds eight distinct proposals to two survivors and retrains all ten candidates on the same three seeds. The population is selected using validation returns after costs. Take the median across seeds within each window, then the median across windows. Break ties using doubled-slippage median, worst normal-cost window, and finally the strategy identifier. Retain two strategies after each intermediate round and five after round three. Retention permits a cash-equivalent or losing strategy when the other candidates rank lower.

Each DQN uses a 6,000-decision budget and a finite ten-session episode. Reward points are 100 times the log change in after-cost equity; a transaction has no intrinsic reward. With gamma equal to one, the sum of rewards equals 100 times the portfolio's episode log return. Training reward does not replace the independent Backtrader dollar P&L used for selection.

Run each command once in order. The active roster lives in `artifacts/evolution/active.json`; all round rosters, returns, rewards, ledgers and checkpoint digests remain available for audit. After final evaluation the runner removes superseded tournament model weights and retains the three seed replicas of each of the five active strategies. Earlier studies remain intact. Only the last round applies the pre-existing strict benchmark gate for opening the holdout. The same four validation periods influence all three rounds, so selection after repeated comparison is exploratory.

```sh
.venv/bin/python -m rl_research.evolution 1
.venv/bin/python -m rl_research.evolution 2
.venv/bin/python -m rl_research.evolution 3
```
