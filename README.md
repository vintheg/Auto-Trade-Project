# Autonomous trading research

A CPU-friendly, paper-first framework based on the [shared design conversation](https://chatgpt.com/share/6b2cb038-5ca4-83e8-a899-293cd19026ab). The first runnable slice uses a synthetic daily tape. It emits an auditable decision at each close, applies the prior target at the next open and values holdings at the close.

## Run locally

From the repository root, use Python 3.11 or newer for the dashboard.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m trading.replay
python -m unittest discover -s tests
python -m streamlit run dashboard/app.py
```

## Repository map

| Folder | Responsibility |
| --- | --- |
| data/samples | Versioned synthetic observations |
| research | Forecasting baselines and future offline training |
| trading | Decision policy, simulated execution and event loop |
| runs | Generated replay ledger and model/data metadata |
| dashboard | Read-only Streamlit views over the ledger |
| tests | Timing, accounting and data-integrity checks |
| docs | Milestones and validation criteria |

The simulator assumes full fills in one synthetic instrument, one-unit exposure and fixed per-unit costs. It uses no account credentials. Forward paper trading on fresh data is stage four of the [implementation plan](docs/ROADMAP.md).

## Project goals

1. Run the same forecasting and decision code on historical observations and a forward paper feed.
2. Measure whether a low-compute model improves on simple benchmarks after trading costs.
3. Make every simulated position traceable to its input data, model version and decision.
4. Use forward-paper evidence to assess the gaps that would matter in live conditions.

## Process flow

```mermaid
flowchart TD
    A[Historical snapshots] --> B[Time-ordered training and validation]
    B --> C[Frozen model version]
    D[Replay or forward paper feed] --> E[Validate timestamps and features]
    E --> F[Predict at close]
    C --> F
    F --> G[Decision and exposure checks]
    G --> H[Simulated execution at next open]
    H --> I[Ledger and portfolio valuation]
    I --> J[Streamlit performance, risk and operations]
    I --> K[Compare outcomes with frozen assumptions]
```

## Proposed timeline

| Window | Milestone | Evidence to review |
| --- | --- | --- |
| Starting version | Offline replay and dashboard | Timing and accounting tests pass and seven views render |
| Week 1 | Historical data adapter and calendar | Versioned dataset and point-in-time checks |
| Week 2 | CPU baseline and experiment tracking | Reproducible chronological folds and benchmark results |
| Week 3 | Independent validation | Frozen holdout report and stressed cost estimates |
| Week 4 | Forward-paper event loop | Durable ledger, reconciliation and recovery drills |
| Week 5 | Operational dashboard | Feed freshness, alerts, model version and order lifecycle traceable to recorded events |
| Week 6 onward | Prospective paper observation | Review after the predefined observation window and sample target are met |

The dates are planning estimates. Evidence and sample size determine when a stage is complete.

## Historical daily adapter

Use a single-instrument CSV and an independently sourced schedule covering the entire intended window. The included demonstration is synthetic.

```sh
python -m trading.replay --bars data/samples/historical.csv --calendar data/samples/sessions.csv --as-of 2025-01-14T22:00:00Z --instrument DEMO
```

Bars contain date, open, close and available_at (when that version of the completed bar became observable). The schedule contains date, open_at and close_at. Use ISO session dates, explicit timezone offsets, positive prices and one row per session. Closed days have no schedule entry. A missing scheduled bar fails the import. The adapter checks availability against the close, the snapshot cutoff and the following session open before simulating. The report records both file hashes. Preserve the original files for reproduction. Use consistent raw prices and restrict initial research to windows without splits or dividends until corporate actions are implemented.

The single Streamlit dashboard groups research under MAT, pipeline automation under BOT, account and operational results under OPS, and integration checks and forecast performance under INT. The project roadmap is available before the first run.
