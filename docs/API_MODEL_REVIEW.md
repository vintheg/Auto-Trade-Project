# Paper APIs and model architecture review

Reviewed December 23, 2026. The immediate use case is one Taiwanese equity, daily observations, one simulated share and a CPU-only workstation.

## Which paper API fits?

| Option | Best use here | Constraint to account for |
| --- | --- | --- |
| TWSE OpenAPI plus the local simulator | Keep as the default for TWSE 1101. Public daily observations make each input and resulting simulated fill easy to inspect. | The exchange publishes market data. Our own code determines fills and costs. A daily bar cannot establish order-book depth, queue position or the price at which an odd lot would have executed. [Official dataset](https://data.gov.tw/en/datasets/11549) |
| SinoPac Shioaji simulation | First Taiwan broker sandbox to evaluate for order status, cancellation, position and profit reconciliation. It supports stock quote subscriptions and simulated order management. | Requires authorized API credentials. Its simulator excludes odd-lot orders, which rules out a like-for-like test of the current one-share policy. A separately labeled board-lot experiment could test integration. [Simulation capabilities](https://sinotrade.github.io/tutor/simulation/) |
| Fugle / E.SUN simulation | Alternative Taiwan sandbox when the project has authorized access through the supported broker account. | Provider setup involves account-specific approval and a simulation configuration. The prerequisite documentation is insufficient to establish historical fill fidelity. [Provider prerequisites](https://developer.fugle.tw/docs/trading/prerequisites/) |
| Alpaca paper | Keep as a candidate for a separate US-equities experiment. Its simulator matches paper orders against quotes and supports partial fills. | Venue, currency and data entitlements differ from the Taiwan project. Paper-only data access uses IEX, and the fill model omits effects including queue position and market impact. [Paper specifications](https://docs.alpaca.markets/us/docs/paper-trading) |

For any broker experiment, compare a recorded sequence of acknowledgments, fills and position changes against the durable local journal. Keep broker and local-simulation account IDs separate so the dashboard cannot pool their trade expectancy.

## Which forecasting architecture fits?

**Keep the zero forecast as the hurdle and ridge as the first trainable candidate.** In the repository’s 2025 benchmark, validation mean absolute error in TWD per share was 0.2546 for zero, 0.2598 for ridge, 0.2797 for shallow boosting and 0.4611 for the three-session OLS placeholder. Zero won this particular comparison. These errors measure the next session’s open-to-close move. Closed-trade profit includes costs and can span overnight exposure. [Local benchmark](../research/benchmark.py)

Fit ridge on completed-session lag features with scaling fitted inside each training fold. Its coefficient penalty gives a lightweight way to control sensitivity to correlated price lags. Reconsider shallow boosting when more instruments, market regimes and timestamped explanatory variables are available. Published results favoring trees and neural networks concern cross-sectional asset pricing, a materially different dataset and target. [Ridge documentation](https://scikit-learn.org/stable/modules/generated/sklearn.linear_model.Ridge.html) · [Gu, Kelly and Xiu](https://www.nber.org/papers/w25398)

Use chronological folds, purge labels that cross a fold boundary and reserve a fresh period after model selection. Keep the decision rule and costs fixed when comparing architectures. Log both forecast error and end-to-end account results, including open P&L and closed-trade count. A challenger earns its own prospective paper run only after it improves on predeclared criteria across multiple windows. [Time-series validation](https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.TimeSeriesSplit.html)

## Whole-project framework decision

| Reference | Applicable design | Change in this project |
| --- | --- | --- |
| [LEAN module layout](https://github.com/QuantConnect/Lean/tree/master/Algorithm.Framework) | Keep signal, target, execution and risk responsibilities distinct. | Keep the MAT model registry and policy independent of persistence. Historical and forward processing now call the same one-session transition. |
| [NautilusTrader reconciliation](https://github.com/nautechsystems/nautilus_trader/blob/develop/docs/concepts/execution/reconciliation.md) | Track execution identity and recover from recorded state. | The SQLite journal links fills to prior decisions, stores fill prices and costs, and resumes from the last committed cash, position and peak. |
| [Microsoft Qlib record templates](https://github.com/microsoft/qlib/blob/main/qlib/workflow/record_temp.py) | Save evaluation evidence separately from operational records. | Each offline benchmark writes a separate dated-by-filesystem JSON artifact with dataset fingerprint, selection scores, holdout dates and errors. It uses the registry's actual OLS implementation. |

A practitioner discussion highlights a concrete failure mode: sharing strategy code still leaves restart and missed-open handling to the application. We used that as a test scenario. Concurrent captures of the same session yield one journal entry; a failed model transition leaves previous entries intact. SQLite's one-writer transaction semantics provide the serialization. [Practitioner discussion](https://www.reddit.com/r/algotrading/comments/kjhdjv) · [SQLite transaction documentation](https://www.sqlite.org/lang_transaction.html)

For one instrument and one daily writer, keep the Python simulator, SQLite and Streamlit. Revisit a full execution engine when broker acknowledgments, partial fills or multiple accounts require a more complex order lifecycle.
