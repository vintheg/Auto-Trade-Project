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

## Replay a recorded market session

The first captured snapshot contains TWSE security 1101 for December 23, 2026. Prices are in New Taiwan dollars. The capture preserves the original instrument record and the HTTP response metadata. The server reported a last modification at 21:20:45 UTC on December 23. The adapter uses the later observed HTTP response time as a conservative availability bound. First publication time is unknown. This capture arrived after the following session opened, so it cannot support a decision at that open.

```sh
snapshot=data/snapshots/twse-1101-20261223
python -m trading.replay --bars "$snapshot/bars.csv" --calendar "$snapshot/sessions.csv" --as-of 2026-12-24T05:58:03Z --instrument TWSE:1101
```

The session date was independently cross-checked against FTSE Russell’s December index notice and the regular Taipei trading hours. The one-session run verifies ingestion and valuation. Model accuracy requires a sequence of timely observations with subsequent outcomes. [FTSE Russell session notice](https://research.ftserussell.com/products/index-notices/home/getnotice/?id=2622803) · [TWSE market hours](https://exchanges.com/stocks/taiwan-stock-exchange)

Price data © Taiwan Stock Exchange, distributed under Taiwan’s Open Government Data License v1.0. The CSV converts the source date to ISO format and selects the opening and closing price. [Official dataset](https://data.gov.tw/en/datasets/11549) · [License](https://data.gov.tw/license)

## Daily paper account

Open Streamlit and select **TWSE paper account → Refresh market data** to capture Taiwan Cement's latest completed daily bar. For a headless refresh use `python -m trading.feed`. Both entry points use the same local SQLite ledger. Each date is captured once. The first capture starts the baseline with NT$1,000 of simulated cash. Subsequent captures build the signal history. Refresh on each session to build a continuous record. An observation received after the following open, or a gap beyond a normal weekend, suppresses the pending fill. An exchange holiday can therefore suppress a fill conservatively.

OPS shows gross and net P&L, total modeled costs, marked equity, filled trades, cash and holdings. Historical replay has its own selectable account view. The TWSE source publishes end-of-day data. Refresh is manual or command-driven. [Market-data API](https://openapi.twse.com.tw/v1/exchangeReport/STOCK_DAY_ALL)

For a future US equities integration, Alpaca is a candidate with separate paper and live environments. This project currently uses local simulated execution. [Provider documentation](https://docs.alpaca.markets/us/docs/paper-trading)

## Bot architecture and placeholder registry

MAT owns a small Git-versioned registry in `research/registry.py`. Each entry binds a prediction function, its observation window and a decision rule. BOT resolves the pair once per simulation. OPS prices fills and accounts for costs. INT compares the forecast direction with the following session’s observed move. Both historical and paper runs use this path.

The initial entry, `ols-trend-v1`, fits a straight line to the three most recent completed open-to-close price changes, indexed 0, 1 and 2. It evaluates the fitted line at index 3. The first two sessions are warm-up. The decision rule `positive-one-unit-v1` targets one paper unit for a positive forecast and zero otherwise. Execution first becomes eligible at the following open. Three observations exercise the framework cheaply. Predictive usefulness remains untested.

LEAN’s separate alpha, portfolio, risk and execution modules informed the forecast-to-target boundary. NautilusTrader’s shared strategy execution across environments informed the common simulation path. Both are architectural references. New model or decision behavior should receive a new version ID so saved run reports remain interpretable. [LEAN framework](https://github.com/QuantConnect/Lean/tree/master/Algorithm.Framework) · [NautilusTrader architecture](https://github.com/nautechsystems/nautilus_trader)

## Historical backtest, trade expectancy and events

Run `python -m trading.archive --year 2025` to download monthly raw Taiwan Cement prices into the local cache. Select **TWSE historical backtest** and choose a model in the sidebar. OPS pairs each buy with its sell, deducts both fills’ costs, and marks an open position at the latest close. Its empirical EV is the mean net result of the selected model’s closed trades, across the full run or the most recent 20. Each source and model has its own ledger. The paper view checks its local database for changes every 30 seconds while open. Fetching new exchange data still requires a refresh. [Exchange history](https://www.twse.com.tw/en/trading/historical/stock-day.html)

The 2025 archive contains 242 priced sessions. August 13 had no quoted open or close. This research sample uses revised raw prices and a next-observed-open fill assumption; historical publication timestamps, exchange fees, taxes, dividends and other corporate actions are outside this replay. Historical data stays local. Preserve the downloaded CSV and its dashboard hash for reproducibility.

BOT can fetch the latest Taiwan Cement material disclosures on demand. The daily source covers issuer announcements. It provides a statement timestamp and can lag the original release. The dashboard shows the retrieval time. Historical news features would require archiving first-seen timestamps, handling revisions and joining only events visible at decision time. [Dataset and fields](https://data.gov.tw/en/datasets/18415) · [OpenAPI specification](https://openapi.twse.com.tw/v1/swagger.json)

## Model selection on a CPU

With scikit-learn installed, run `python -m research.benchmark` after downloading history. The fixed candidates use the three most recent completed intraday moves to predict the next move in TWD. Four expanding validation folds compare zero, standardized ridge, shallow gradient boosting and the registry OLS formula by mean absolute error. One boundary observation is purged; the last 20% is held back until selection. On the 2025 download, validation MAE was 0.2546 for zero, 0.2598 for ridge, 0.2797 for boosting and 0.4611 for OLS. The selected zero forecast returned 0.2312 TWD MAE on 48 holdout labels. These are forecast errors. Trade EV measures a different objective.

Keep the zero forecast as the research hurdle. Ridge is the first trainable candidate for a longer sample. Repeat across calendar regimes and evaluate net P&L including realistic costs against cash and passive exposure before promoting any model. Evidence for nonlinear models in cross-sectional asset pricing motivates a tree challenger for richer datasets. It does not establish an optimum for this single stock and horizon. [Walk-forward split documentation](https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.TimeSeriesSplit.html) · [Gu, Kelly and Xiu](https://www.nber.org/papers/w25398)

For future broader current-events coverage, GDELT offers a searchable multilingual news API. The dashboard currently reads the Taiwan issuer feed. [GDELT DOC API](https://blog.gdeltproject.org/gdelt-doc-2-0-api-debuts/) · [Independent project review](docs/CRITICAL_REVIEW.md)

## Durable paper history

The active paper account starts fresh in `runs/paper-journal.sqlite3` with NT$1,000. Each new date commits its source prices, model and decision identifiers, next target, simulated fill, costs, cash, position and marked equity in one transaction. Reports read the committed entries. The old observation-only database is retired. Back up the active journal to preserve paper history. Historical replay and offline benchmark reports remain separate. [Framework and API review](docs/API_MODEL_REVIEW.md)
