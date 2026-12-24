# Implementation plan

The shared discussion calls for local CPU training, replaceable prediction and decision modules, reproducible experiments, and separate views for engineering progress, operating health and quantitative results. The fixture exercises their interfaces. Its returns carry no empirical weight.

| Stage | Work product | Acceptance check |
| --- | --- | --- |
| 1 · Data contract | Choose one instrument, session calendar and licensed daily feed. Store immutable snapshots, event time, availability time, splits, dividends and missing-session reasons. | Replay a split, holiday, duplicate and late correction. Features use only values available at decision time. |
| 2 · Research | Register target horizon, benchmark, costs, drawdown budget and evaluation criteria before fitting. Train a regularized linear model on CPU. Compare against cash, passive exposure and the fixed baseline under the same cost assumptions. | Run chronological walk-forward folds with all preprocessing fitted inside training windows. Purge overlapping labels. Freeze parameters before opening a final untouched period. |
| 3 · Evidence | Record each trial, seed, dataset hash, code revision, model artifact, license, elapsed time and peak memory. Compare net returns, turnover, drawdown, exposure, sample size and block-bootstrap uncertainty. | Reproduce a trial from its manifest. Repeat with delayed fills, wider spreads and higher fees. Reject candidates whose advantage depends on one interval or an optimistic assumption. |
| 4 · Forward paper | Feed timestamped observations into the same model and policy. Journal intents, partial fills, rejects and cancellations in SQLite with stable IDs. Reconcile holdings on restart. | Replay captured sessions and match intents exactly. Inject duplicate events, disconnects and stale quotes. Verify halt, recovery and zero duplicate fills. |
| 5 · Dashboard and operations | Extend the four epic views with experiment comparison, benchmark-relative results, realized and unrealized P&L, cost attribution, fill latency, data freshness, heartbeat, exposure limits and alert history. Keep project milestones separate from measured outcomes. | Each metric links to a run or ledger entry. Disconnect the feed and confirm stale indicators, alerts and halted decisions. |
| 6 · Transfer assessment | Freeze a candidate before a prospective paper window. Compare forecast errors, spread, missed fills and drawdown with predeclared ranges. Document liquidity, impact and queue assumptions that paper fills cannot validate. | Produce a signed-off gap report with discrepancies, uncertainty and reasons to stop. Any future real-money deployment requires separate eligibility, controls and independent review. |

## Epic ownership and next acceptance checks

| Epic | Delivered | Next milestone |
| --- | --- | --- |
| MAT · Research and model development | Deterministic direction baseline and signal history | Register the horizon and fit a CPU baseline inside chronological training folds. |
| BOT · Application architecture and automation | Historical CSV adapter and schedule validation | Import a licensed single-instrument snapshot with documented calendar and publication-time provenance. |
| OPS · Simulation, accounting and monitoring | Simulated fills, equity, costs, drawdown and audit export | Reconcile a durable order journal after interrupted replay. Eventual live operations remain a separate assessment. |
| INT · System integration and model performance | Input integrity tests, next-session directional scoring and accounting checks | Exercise corporate actions and corrections end to end, then report frozen holdout performance against benchmarks. |
