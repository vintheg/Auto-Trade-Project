# Research training hub

Use the local research environment containing the round-three artifacts, IEX cache and research dependencies. The hosted dashboard provides the configuration editor and the published development comparison. The local worker owns the checkpoints and runs the actual experiments.

```sh
ALPACA_RESEARCH_WORKER=1 .venv/bin/streamlit run dashboard/app.py --server.address 127.0.0.1 --server.port 8511
```

Open the Training loop hub, set the rules, risk veto, costs and DQN parameters, and choose **Run local study**. The CLI accepts the same JSON with `python -m rl_research.hub --config study.json`. The risk veto checks the candidate instrument’s completed high–low range divided by its close at a scheduled decision. It can exit an existing position. Decisions occur every 13 regular-session bars; fills use the next open. Trading costs apply during training and validation.

Every run records parameters, rule/evaluator code digests, the data manifest digest, parent model hashes, progress, episode rewards, equity replay and window scores in a unique folder under `artifacts/hub`. A process lock allows one study at a time. Only a successfully completed study updates the atomic latest-study pointer. A failed worker leaves the previous contender available. If the machine is forcibly stopped, the OS releases the lock; an abandoned run can retain its last running status.

The first parent is the highest-ranked active round-three strategy. Each study includes all three frozen parent seeds as a comparator, a warm-start challenger using each parent seed's neural-network weights and a fresh optimizer/replay buffer, and the requested rule challengers. Other rule architectures start fresh. All use training bars only. The independent broker evaluates on the same four development windows, both cost settings, and the same four baselines. Rank by median normal-cost return across windows after taking the median across seeds per window; break ties with stressed median and worst normal-cost window. Exact ties retain the incumbent. The previous contender keeps its original rule veto when evaluated. A new contender's checkpoint paths, hashes and rule configuration feed the next study. This is research selection on reused dates; a top rank alone gives no evidence of improvement on new dates.

## Matched timing experiment

The control enumerates every feasible reassignment of accepted SPY exposure blocks in each ten-session window, preserving the eligible entry clock time, elapsed duration, number of invested bars and terminal mark treatment. Each schedule uses whole shares and reinvests its own after-cost equity. This matches timing opportunity and invested duration, while share rounding can change invested dollars. The observed schedule must reconcile to the original Backtrader equity. Percentile ranks or positive differences on the previously explored dates do not establish statistical significance.

The frozen checkpoint for seed 29 and prospective analysis are specified in `dashboard/forward-study/protocol.json`. To complete the fresh comparison with authorized data, run the following from the project root. The dates are reserved for the frozen overnight strategy. Hub jobs never select or train on them.

```sh
.venv/bin/python -m rl_research.history 2026-01-02 2026-06-30 --feed iex --prompt-keys
.venv/bin/python -m rl_research.forward artifacts/history/2026-01-02_2026-06-30_iex
```

An already authorized split-adjusted Alpaca export can supply the same cache. The forward evaluator verifies the checkpoint and date manifest, writes a one-use receipt, checks independent broker accounting and saves per-window results under `artifacts/forward-2026H1`.

## Future paper adapter

`rl_research.preview.inspect_decision(bars, cash, shares, as_of, seed, study_id)` accepts the current marked portfolio and a panel from the beginning of the simulation episode through the last completed bar. It verifies the clock, required sessions, finite prices, volumes, ledger and checkpoint, then reports the proposed instrument, learned gate, resulting target and model identity. An off-clock result has no target. The caller supplies one of the three persisted seed IDs and an explicit episode start. The explicit immutable study ID pins the model across subsequent research promotions. No order routing, retraining on incoming ticks or live connection is enabled.
