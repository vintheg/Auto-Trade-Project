from pathlib import Path
import json

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
st.set_page_config(page_title="Paper trading monitor", layout="wide")
st.title("Paper trading monitor")
st.caption("Local research environment · synthetic daily replay")
report = ROOT / "runs/latest.json"
if not report.exists():
    st.info("Generate the first report with python -m trading.replay")
    st.stop()
run = json.loads(report.read_text())
df = pd.DataFrame(run["sessions"]).set_index("date")
last = df.iloc[-1]
pnl = last.equity - run["initial_cash"]
perf, market, model, orders, risk, ops, project = st.tabs([
    "Performance", "Market data", "Models & experiments", "Orders & holdings",
    "Risk", "Operations & audit", "Development"])
with perf:
    columns = st.columns(4)
    for col, label, value in zip(columns, ["Ending equity", "Gross P&L", "Costs", "Net P&L"],
                                 [last.equity, pnl + df.cost.sum(), df.cost.sum(), pnl]):
        col.metric(label, f"${value:,.2f}")
    st.line_chart(df[["equity"]])
    st.caption("Open holdings are marked at the last close. Each unit traded incurs one cent each for fees and price friction.")
with market:
    st.write(f"{len(df)} synthetic sessions · {df.index[0]} through {df.index[-1]}")
    st.line_chart(df[["open", "close"]])
    st.dataframe(df[["open", "close"]])
    st.caption("Dataset SHA-256")
    st.code(run["data_sha256"])
with model:
    st.subheader(run["model"])
    st.write("Last close minus prior close is the baseline score. A positive score targets one simulated unit at the following open.")
    st.dataframe(df[["close", "score", "next_target"]])
    st.caption("Training, independent validation and model registry are planned.")
with orders:
    st.metric("Ending units", int(last.units))
    st.dataframe(df[["quantity", "status", "cost", "units", "cash"]])
with risk:
    st.metric("Maximum drawdown", f"{df.drawdown_pct.max():.2f}%")
    st.line_chart(df[["drawdown_pct"]])
    st.write("Policy limits exposure to one long unit. The simulator rejects unaffordable entries.")
with ops:
    st.write("Historical replay completed through", df.index[-1])
    st.caption("Live feed health, latency and process heartbeat require the forward-paper service.")
    st.dataframe(df)
    st.download_button("Download run record", report.read_bytes(), "replay.json")
with project:
    st.markdown((ROOT / "docs/ROADMAP.md").read_text())
