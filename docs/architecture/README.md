# Research and paper operations architecture review

Review date 2026-12-26 · Base e0b60c2 plus local work in progress · Proposal for independent review before migration.

Start with the findings below. Download this directory and open [the interactive flow guide](index.html) locally for a keyboard-accessible walkthrough. GitHub renders the diagrams directly on this page.

## Current system and review scope

| Area | Current responsibilities | Migration concern |
|---|---|---|
| trading/ | TWSE archive and schedule validation, retrospective replay, daily feed capture, policy, ledger and issuer events | Archive import belongs with datasets. Preserve the timing and Decimal accounting behavior of the daily engine. |
| research/ | CPU benchmark, versioned forecast and decision pairs, working-tree outcome protocol and statistical/tree challengers | Keep event probabilities, price forecasts and desired holdings as separate typed outputs. |
| rl_research/ | IEX history, environments, independent Backtrader evaluation, active bots, archived proposals, experiments, evolution, frozen forward study, hub, preview and publication | Keep training dependencies behind a worker boundary. Preview is a decision adapter, not an operating account. |
| dashboard/ | Streamlit entry points, Plotly charts, training and boost configuration, packaged studies and forward-study files | Preserve historical links and published results during cutover. |
| data/, runs/, artifacts/ | Samples and receipted snapshots, local journal and generated research outputs | Give each dataset and artifact a manifest and retention owner. Keep large caches outside the application package. |
| tests/, docs/, root configuration | Accounting, timing, replay, journal and study regressions, research protocols, split runtime requirements and Streamlit configuration | Carry existing fixtures and protocol decisions into each migration gate. |

Review includes uncommitted candidate, boost and dashboard modules. Those files and the five reference screenshots were present locally and are outside this documentation change. Historical bundles were inventoried as outputs. Strategy profitability and dashboard latency were not benchmarked.

## Findings in priority order

1. **Account identity and historical truth.** [feed.record](../../trading/feed.py) already wraps bar, decision, fill and balance in one SQLite transaction, rejects revised sessions and pins model metadata. Its primary key is the day, and IDs embed one instrument. A second account, instrument or policy cannot safely share that namespace. Preserve historical IDs and add account, run, instrument, venue, currency, event type, sequence and schema version before supporting multiple bots.
2. **Different meanings of daily profit.** [views.daily_profit](../../dashboard/views.py) differences each research window's closing equity and starts from an assumed capital of 10,000. [The dashboard](../../dashboard/app.py) offers alternative seeds, cost factors and overlapping strategy scenarios. Adding these values would count hypothetical capital multiple times. Compute account-day profit from reconciled closing equity less prior close and net external flows, using the venue session and opening capital for the first day. Show realized, unrealized and fees with a reconciliation to net change. Show reporting currency and missing marks; aggregate across currencies only with timestamped FX.
3. **Research publication doubles as a UI storage contract.** [Publisher](../../rl_research/publish_results.py) and [reader](../../dashboard/views.py) agree on folder, split, day, bot, seed, factor and nested compressed member names. The cached reader keys by arguments, so replacing content at a path risks stale results. Introduce immutable manifest IDs, an indexed query interface and legacy readers. The app discovers studies on disk but offers a hardcoded selection order.
4. **Job lifecycle crosses the screen boundary.** [Training hub](../../dashboard/training_hub.py) runs a forward process synchronously and launches detached training with a log path in session state. Browser loss complicates job discovery. Persist job IDs, status, worker leases and cancellation independently. Training cancellation and paper execution halt require distinct commands.
5. **Model lineage stops before paper deployment.** [Daily capture](../../trading/feed.py) imports the research registry and replay implementation. [Five-minute evaluator](../../rl_research/evaluator.py), [forward study](../../rl_research/forward.py) and [preview](../../rl_research/preview.py) have different input and execution contracts. A passing US study cannot directly replace the daily TWSE policy. Require matching feature schema, instrument universe, calendar, currency, timeframe and execution assumptions at admission.
6. **Shutoff lacks a durable operator contract.** The capture transaction has a duplicate/revision guard but no persisted operator halt checked at simulated order acceptance. A dashboard toggle alone cannot stop an independent worker. Define and test the interlock before enabling controls.

## Proposed ownership and interfaces

Start with packages and separate processes in this repository. Keep SQLite for a single local paper writer and immutable files for study bundles. Revisit storage after measuring concurrent readers, retention and writer contention.

| Proposed location | Owns | Permitted boundary |
|---|---|---|
| packages/contracts | Versioned event, strategy manifest, model input and command schemas | No imports from apps or trainers |
| services/research | Ingestion, datasets, CPU/RL candidates, evaluation, registry and publication | Reads frozen catalog snapshots; emits reviewed manifests |
| services/execution | Paper feed, admitted inference, limits, orders, accounting and journal | Single ledger writer; loads approved compatible artifacts |
| services/catalog | Incremental journal export, validation, immutable datasets and lineage | Read-only execution connection |
| apps/api and apps/dashboard | Read projections, job submission, authenticated commands and status | No direct database writes from browser |
| tests and fixtures | Legacy regression fixtures, replay parity and cross-boundary contracts | Run on every migration |

### Research and MLOps

```mermaid
flowchart LR
  H[Historical snapshots] --> D[Versioned datasets]
  P[Paper catalog] --> D
  D --> F[As-of features and matured labels]
  F --> T[Chronological training]
  T --> V[Validation against frozen baselines and costs]
  V --> G{Pass preregistered gate?}
  G -->|No| A[Archive run and diagnostics]
  G -->|Yes| O[Locked forward evaluation]
  O --> R[Review artifact and manifest]
  R --> S[Approve compatible paper version]
  S --> M[Monitor drift and outcomes]
  M --> P
```

Record dataset hash, availability cutoff, label horizon, split IDs, seed, code revision, dependency lock, parameters, costs and model digest. Purge boundary-crossing labels and embargo overlapping horizons. Keep the held-out cohort sealed until selection freezes. Log every attempted candidate, including rejected ones. Monitor feature coverage, delayed outcomes and execution differences by version. Roll back by activating a prior compatible manifest for future decisions and recording its effective sequence.

### Paper runtime and feedback

```mermaid
flowchart TD
  Feed[Validated completed session] --> Infer[Versioned inference]
  Infer --> Guard{Healthy and enabled?}
  Guard -->|Yes| Exec[Simulate eligible fill]
  Guard -->|No| Skip[Record suppression reason]
  Exec --> J[Atomic journal and account mark]
  Skip --> J
  J --> API[Read projections]
  API --> UI[Operator dashboard]
  UI --> Cmd[Authorized audited command]
  Cmd --> Guard
  J --> E[Incremental export by commit sequence]
  E --> C[Validate counts and reconciliation]
  C --> Catalog[Immutable catalog partitions]
  Catalog --> Research[Point-in-time research snapshot]
```

Bridge contract: retain original decision and parent order IDs, observation availability, decision, intended execution and fill times, signed quantity, prices, fees, account currency, strategy version and resulting balances. Export no-trade decisions as well as fills. Advance the consumer watermark only after durable partition publication. Deduplicate by source/account/event ID and version, quarantine conflicting payloads, and represent corrections as linked revisions. Re-export after interruption must produce identical counts, sums and snapshot hashes. Backfill existing journal rows through a versioned adapter and flag unknown fields. A research snapshot freezes the watermark and includes only observations available at its cutoff.

Halt is latched and effective at the execution writer. Serialize command acceptance against simulated order acceptance, record operator, reason, scope and effective sequence, suppress pending intents and acknowledge applied state. Continue marking existing positions and displaying exposure. Flattening requires a separate explicit command. On restart, stale data, unresolved reconciliation or loss of control state, block new exposure. Resume requires a fresh authorized command and healthy reconciliation. Keep a local operator path for a disconnected browser. Reserve an execution-adapter interface for a later, separately reviewed live-market project.

## Dashboard and reference review

| Local reference | Observed visual | Proposed interaction and evidence |
|---|---|---|
| IMG_5559 | Parameter surface, equity trace and distribution panels | Select a parameter cell to show its validation window, sample size and corresponding curve. |
| IMG_5560 | Candlestick price chart | Select a decision or simulated fill to inspect timestamp, model version, inputs, intended position and actual fill. |
| IMG_5561 | Distribution chart beside a probability readout | Pair estimates with event definition, method, calibration and sample count. |
| IMG_5562 | Many simulated paths and summary lines | Plot quantile bands and selected paths. Label simulation assumptions and distinguish observed equity. |
| IMG_5563 | Red/green calendar grid | Drill from month to account-day reconciliation and fills. Add signed numbers and accessible table view. |

Separate research comparisons from account operations in navigation. Pin mode, account, last mark, worker heartbeat and halt status on operations screens. Parameters are versioned drafts with validation, diff, approval and activation history. Every inference drill-down should identify its dataset or feed vintage and any suppression reason. The screenshots establish interaction goals only; their performance claims supply no trading evidence.

| Platform | Fit for this workload | Cost or limitation |
|---|---|---|
| Streamlit + Plotly | Reuse existing Python views and isolate costly refreshes with fragments. Strong baseline for research. | Each chart interaction, rerun and ledger decode needs measurement. File layout and worker coupling survive a UI-only rewrite. [Fragment execution](https://docs.streamlit.io/develop/concepts/architecture/fragments) |
| Dash + Plotly | Python-first linked charts with clientside callbacks for zoom and filtering. Lowest migration effort for current Plotly work. | Complex callbacks and large payloads still need state and transport design. [Clientside callbacks](https://dash.plotly.com/clientside-callbacks) |
| React + TypeScript, Apache ECharts and Python API | Preferred prototype for a persistent operator console. Chart events support drill-down and zoom while application state tracks filters, commands and acknowledgements independently. | Adds a frontend build, API schema and integration tests. [ECharts event model](https://echarts.apache.org/handbook/en/concepts/event/) |

Decision gate: replay the same largest published window and synthetic paper event stream in each prototype. On the same documented laptop/browser record cold load, p95 filter-to-paint, memory, bytes transferred, disconnect recovery and command acknowledgement. Proposed targets: cold view within 3 seconds, local filter within 200 ms, applied halt visible within 1 second on a healthy local worker. Stale or unacknowledged commands must remain visibly pending. Test keyboard navigation, narrow screens and equivalent tabular data. Prefer Dash if it meets those requirements with materially less maintenance. No performance ranking is established yet.

## Sequential implementation and independent review gates

Land one reviewable change at a time. Advance only after the listed evidence is attached.

1. **Freeze the baseline.** Record commands, dependencies, legacy journal fixture, bundled study hashes and example outputs. Gate on reproducible test results and exact account balances.
2. **Extract contracts and package boundaries.** Introduce schemas and compatibility shims before moving imports. Gate on old CLI entry points and study URLs resolving, and unchanged golden replay results.
3. **Isolate the paper writer and interlock.** Move capture behind the execution interface. Test halt/accept races, process restart, duplicate commands and stale feed. Roll back to a halted writer if reconciliation fails.
4. **Build the catalog bridge.** Run shadow exports, backfill a copy and compare every decision, fill, fee, closing position and mark. Interrupt publication and replay it twice before switching research reads.
5. **Separate research jobs and promotion.** Move worker lifecycle outside Streamlit. Reproduce one baseline and one learned candidate from manifests. Reject incompatible promotion and replay rollback.
6. **Select the dashboard platform.** Benchmark all three candidates on identical fixtures and record results in a decision record. Keep the current dashboard available through parity review.
7. **Ship read-only views, then controls.** Compare equity, inference and fills against fixtures across sessions and time zones. Enable commands after permission, acknowledgement, restart and disconnect drills pass.
8. **Cut over and archive compatibility paths.** Dual-read a complete evaluation window and paper session sequence. Review discrepancies before switching defaults. Retain the previous reader and journal backup until historical parity is signed off.

Independent reviewer: trace one archived study to its chart, one paper decision to its fill or suppression, and one catalog row back to its source. Verify venue/currency separation, first-day P&L, holdout isolation and halt persistence. Record discrepancies against the corresponding gate before approving implementation.
