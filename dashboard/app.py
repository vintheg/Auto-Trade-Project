from pathlib import Path
import json
import sqlite3
import sys
from decimal import DecimalException
from urllib.error import URLError

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from trading.feed import capture, paper_report
from trading.replay import replay, SOURCE

st.set_page_config(page_title="Paper trading monitor", layout="wide")
st.title("Paper trading monitor")
mat, bot, ops, integration = st.tabs(["MAT · Research", "BOT · Architecture",
                                      "OPS · Simulation", "INT · Validation"])
for panel, objective in zip((mat, bot, ops, integration), (
    "Develop CPU-friendly forecasts and track experiments.",
    "Automate data ingestion, scheduling and reproducible replays.",
    "Operate the paper simulator, reconcile accounts and monitor exposure.",
    "Validate system integration and measure forecast quality.")):
    panel.write(objective)
with st.expander("Project roadmap"):
    st.markdown((ROOT / "docs/ROADMAP.md").read_text())
report = ROOT / "runs/latest.json"
source = st.sidebar.radio("Data source", ["TWSE paper account", "Historical replay"])
if source == "TWSE paper account":
    st.sidebar.caption("Taiwan Cement · TWSE 1101 · completed daily sessions")
    if st.sidebar.button("Refresh market data"):
        try:
            st.sidebar.success(capture())
        except (URLError, TimeoutError, ValueError, KeyError, DecimalException, OSError, sqlite3.Error) as err:
            st.sidebar.error(f"Refresh failed: {err}")
    run = paper_report()
    if run is None:
        st.info("Refresh market data to start the paper ledger.")
        st.stop()
else:
    run = json.loads(report.read_text()) if report.exists() else replay(SOURCE.read_bytes())
df = pd.DataFrame(run["sessions"]).set_index("date")
last = df.iloc[-1]
pnl = last.equity - run["initial_cash"]
with ops:
    st.subheader("Portfolio performance")
    columns = st.columns(4)
    for col, label, value in zip(columns, ["Ending equity", "Gross P&L", "Costs", "Net P&L"],
                                 [last.equity, pnl + df.cost.sum(), df.cost.sum(), pnl]):
        col.metric(label, f"{run.get('currency', '$')}{value:,.2f}")
    st.line_chart(df[["equity"]])
    st.caption("Open holdings are marked at the last close. Each unit traded incurs one cent each for fees and price friction.")
with bot:
    st.subheader(run["mode"])
    st.write("Instrument", run.get("instrument", "Synthetic demo"))
    if "calendar_sha256" in run:
        st.write("Snapshot cutoff", run["as_of"])
        st.caption("Session calendar SHA-256")
        st.code(run["calendar_sha256"])
    st.write(f"{len(df)} sessions · {df.index[0]} through {df.index[-1]}")
    st.line_chart(df[["open", "close"]])
    st.dataframe(df[["open", "close"]])
    st.caption("Dataset SHA-256")
    st.code(run["data_sha256"])
with mat:
    st.subheader(run["model"])
    if "model_registry" in run:
        spec = run["model_registry"]
        st.write(f"Paper placeholder · {spec['target']} · {spec['window']}-session linear regression")
        st.write(f"Decision rule: {spec['decision']}. A positive forecast targets one unit at the next eligible open. Warm-up targets zero.")
    else:
        st.write("Last close minus prior close is the baseline score. A positive score targets one simulated unit at the following open.")
    st.dataframe(df[["close", "score", "next_target"]])
    st.caption("New runs record the prediction and decision versions in their downloadable report.")
with ops:
    st.subheader("Executed paper trades")
    fills = df[df.quantity.ne(0)].copy()
    st.metric("Filled trades", len(fills))
    if fills.empty:
        st.info("No fills recorded for this account or replay.")
    else:
        fills["side"] = fills.quantity.map(lambda qty: "Buy" if qty > 0 else "Sell")
        st.dataframe(fills[["side", "quantity", "open", "cost", "units", "cash", "equity"]])
    st.subheader("Orders and holdings")
    st.metric("Ending units", int(last.units))
    st.dataframe(df[["quantity", "status", "cost", "units", "cash"]])
with ops:
    st.subheader("Risk")
    st.metric("Maximum drawdown", f"{df.drawdown_pct.max():.2f}%")
    st.line_chart(df[["drawdown_pct"]])
    st.write("Policy limits exposure to one long unit. The simulator rejects unaffordable entries.")
with ops:
    st.write("Latest recorded session", df.index[-1])
    st.caption("Live feed health, latency and process heartbeat require the forward-paper service.")
    st.dataframe(df)
    st.download_button("Download run record", json.dumps(run, indent=2), "replay.json")
with integration:
    st.subheader("Forecast direction at the next session")
    change = (df.close - df.open).shift(-1)
    scored = change.notna() & df.score.ne(0) & change.ne(0)
    count = int(scored.sum())
    accuracy = ((df.score[scored] > 0) == (change[scored] > 0)).mean()
    st.metric("Directional accuracy", f"{accuracy:.1%}" if count else "Unavailable")
    st.caption(f"{count} scored forecasts. Compares the signal with the following open-to-close move. Zero signals, flat outcomes and the final unlabeled session are excluded.")
    mismatch = (df.equity - df.cash - df.units * df.close).abs() > 0.000001
    st.metric("Sessions with accounting differences", int(mismatch.sum()))
    st.caption("Replay diagnostics only. Independent walk-forward and holdout evaluation are pending.")
