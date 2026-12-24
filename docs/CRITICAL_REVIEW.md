# Independent engineering review

Reviewed the working tree on December 23, 2026, including the paper feed, historical import, registry, simulation, accounting, Streamlit dashboard, event reader, tests and project documentation. The main decision is whether the framework can support paper research. The annual replay reconciles at the trade level. Evidence for a profitable strategy or a live deployment is still missing.

## Findings

| Priority | Finding and evidence | What would resolve it |
| --- | --- | --- |
| High | The paper database stores observations. The report rebuilds fills and balances from those observations. A change in execution logic, costs or the model chosen for replay could alter the displayed historical account. | Persist versioned decisions and fills as they occur. Reconcile their IDs, cash and holdings after restart. |
| High | The monthly archive contains raw reported prices. The import lacks first-publication timestamps and corporate-action entitlements. It drops a no-price row on August 13, 2025. The replay uses the following available row for execution. | Compare the series to a venue calendar and action ledger. Record suspensions and classify gaps. Preserve input vintages and test a holding through a dividend or split. |
| High | The paper simulator assumes a whole simulated unit fills at the daily open with NT$0.02 combined cost per side. It has no evidence that this unit size, price or cost is attainable. The position can stay open across nights while the forecast targets one intraday move. | Validate market-specific execution assumptions. Attribute overnight and intraday P&L separately. Compare fill-based strategy returns and forecast errors independently. |
| Medium | The weekday-gap check suppresses a timely signal across an exchange holiday. Two consecutive observed dates can also bridge missing market sessions in a historical file. | Use the actual venue session calendar and track each skipped reason. Add a holiday, suspension and missed-capture regression fixture. |
| Medium | EV averages net P&L on closed trades. A long-lived open loss stays outside the sample, multiple trades share market conditions, and choosing the better model on this same year introduces selection bias. | Display open marks beside EV. Freeze a model before a prospective or held-out evaluation, report exposure and sample size, and estimate uncertainty in chronological blocks across multiple periods. |
| Medium | The issuer-disclosure endpoint returns a daily snapshot. The statement timestamp and the first time our system could have observed it can differ. A current headline displayed beside an old replay can invite hindsight. | Keep current disclosures labeled as context. Persist first-seen times, stable IDs and revisions before testing any event feature. |
| Medium | The generic CSV schedule validator accepted a February 1 session labeled with January 1 open, close, availability and cutoff in the reviewed revision. This allows a mislabeled session to pass the cutoff. | Require the schedule's exchange-local session date to agree with its label for supported daytime sessions. Retain a malformed-calendar test. |

## Independent checks

The standard-library tests passed in the reviewed tree. A separate four-session timing probe filled one simulated unit when the prior signal was available the evening before the open. Moving that observation to the following evening suppressed the fill.

The locally downloaded 2025 TWSE 1101 file contained 242 priced sessions. Its normalized CSV SHA-256 was `4f9417d125ab68d26d72481e2683bcbe17625531f2177545fe7edc559097a7cd`. I recomputed the sum of net trade outcomes, including the final mark on any open position, against ending equity less initial cash.

| Model | Closed trades | Wins / losses | Mean closed-trade net P&L | Reconciliation difference |
| --- | ---: | ---: | ---: | ---: |
| Three-session OLS | 56 | 17 / 39 | −NT$0.1471 | NT$0.00 |
| One-session persistence | 56 | 13 / 43 | −NT$0.2105 | NT$0.00 |

These figures describe one security, one retrospective year and the simulator's cost assumptions. The arithmetic reconciles for both models. A market feed outage, exchange execution quality, corporate-action treatment and prospective profitability remain outside these checks.

## Fixes following review

The paper account now explicitly uses the original OLS version even if the research default changes. Execution and fee rules still require a durable fill journal to preserve earlier runs across engine changes. The date-label defect was fixed and a regression test now rejects inconsistent labels. OPS shows open-position P&L beside closed trades, and INT names the forecast/holding-period difference.

The observation-only paper account was subsequently retired. The replacement commits decisions, fill identity, costs and account state atomically per capture and serves historical entries directly. Restart, duplicate-capture and rollback checks cover local simulation. Broker-side reconciliation remains future work.
