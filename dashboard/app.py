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
from research.registry import REGISTRY
from trading.archive import ARCHIVE
from trading.events import disclosures
from trading.paper import trade_ledger, expectancy
from trading.feed import DB, capture, paper_report
from trading.replay import replay, SOURCE

st.set_page_config(page_title="Paper trading monitor", layout="wide")
st.title("Paper trading monitor")
ops, bot, mat, integration = st.tabs(["OPS · Trades & profit", "BOT · Data & events",
                                      "MAT · Model", "INT · Validation"])
with st.sidebar.expander("Project roadmap"):
    st.markdown((ROOT / "docs/ROADMAP.md").read_text())
report = ROOT / "runs/latest.json"
source = st.sidebar.radio("Data source", ["TWSE paper account", "TWSE historical backtest", "Historical replay"])
@st.fragment(run_every="30s")
def watch_paper_ledger():
    modified = DB.stat().st_mtime_ns if DB.exists() else None
    previous = st.session_state.get("paper_revision", modified)
    st.session_state["paper_revision"] = modified
    if previous != modified:
        st.rerun()


if source == "TWSE paper account":
    watch_paper_ledger()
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
elif source == "TWSE historical backtest":
    if not ARCHIVE.exists():
        st.info("Download the historical dataset with python -m trading.archive")
        st.stop()
    model_id = st.sidebar.selectbox("Replay model version", list(REGISTRY))
    run = replay(ARCHIVE.read_bytes(), model_id=model_id)
    run.update(mode="Retrospective daily bars", instrument="TWSE:1101", currency="NT$")
    st.caption("Research replay · raw prices · assumes each close was available before the next open. Dividends and corporate actions are excluded.")
else:
    run = json.loads(report.read_text()) if report.exists() else replay(SOURCE.read_bytes())
df = pd.DataFrame(run["sessions"]).set_index("date")
last = df.iloc[-1]
pnl = last.equity - run["initial_cash"]
with ops:
    st.subheader("Account performance")
    st.caption(f"{run.get('instrument', 'Synthetic demo')} · {df.index[0]} through {df.index[-1]}")
    columns = st.columns(4)
    for col, label, value in zip(columns, ["Ending equity", "Gross P&L", "Costs", "Net P&L"],
                                 [last.equity, pnl + df.cost.sum(), df.cost.sum(), pnl]):
        col.metric(label, f"{run.get('currency', '$')}{value:,.2f}")
    st.line_chart(df[["equity"]])
    st.caption("Open holdings are marked at the last close. Each unit traded incurs one cent each for fees and price friction.")
with bot:
    st.subheader("Issuer announcements")
    if st.button("Check Taiwan Cement disclosures"):
        try:
            st.session_state["events"] = disclosures()
        except (OSError, ValueError, KeyError) as err:
            st.error(f"Disclosure refresh failed: {err}")
    if "events" in st.session_state:
        checked, events = st.session_state["events"]
        st.caption(f"Daily TWSE feed checked {checked}. Current context only.")
        if events:
            st.dataframe(events)
        else:
            st.info("No Taiwan Cement disclosures in the latest daily response.")
    st.subheader(run["mode"])
    st.write("Instrument", run.get("instrument", "Synthetic demo"))
    if "calendar_sha256" in run:
        st.write("Snapshot cutoff", run["as_of"])
        st.caption("Session calendar SHA-256")
        st.code(run["calendar_sha256"])
    st.write(f"{len(df)} sessions · {df.index[0]} through {df.index[-1]}")
    st.line_chart(df[["open", "close"]])
    st.dataframe(df[["open", "close"]])
    st.caption("Journal SHA-256" if source == "TWSE paper account" else "Dataset SHA-256")
    st.code(run["data_sha256"])
with mat:
    st.subheader(run["model"])
    if "model_registry" in run:
        spec = run["model_registry"]
        st.write(f"Paper placeholder · {spec['target']} · {spec['window']}-session window")
        st.write(f"Decision rule: {spec['decision']}. A positive forecast targets one unit at the next eligible open. Warm-up targets zero.")
    else:
        st.write("Last close minus prior close is the baseline score. A positive score targets one simulated unit at the following open.")
    st.dataframe(df[["close", "score", "next_target"]])
    st.caption("New runs record the prediction and decision versions in their downloadable report.")
with ops:
    st.subheader("Profit by trade")
    trades = trade_ledger(run["sessions"])
    ev_window = st.radio("Expectancy sample", ["All closed trades", "Last 20 closed trades"], horizontal=True)
    ev = expectancy(trades, 20 if ev_window.startswith("Last") else None)
    unit = run.get("currency", "$")
    st.metric("Observed net EV per closed trade",
              f"{unit}{ev['mean']:+,.2f}" if ev['count'] else "Awaiting closed trades")
    st.caption(f"{run['model']} · {ev['count']} closed · {ev['wins']} wins · {ev['losses']} losses · {ev['flat']} flat. Mean realized P&L after both fills’ costs; updates with this run and sample.")
    if trades:
        table = pd.DataFrame(trades)
        realized = table.loc[table.Status.eq("Closed"), "Net P&L"].sum()
        unrealized = table.loc[table.Status.eq("Open"), "Net P&L"].sum()
        left, right = st.columns(2)
        left.metric("Closed trades · realized", f"{realized:+,.2f}")
        right.metric("Open position · marked P&L", f"{unrealized:+,.2f}")
        st.caption("One unit per trade. Closed trades include entry and exit costs. Open positions use the latest close and costs incurred so far.")
        st.dataframe(table.iloc[::-1], hide_index=True)
    else:
        st.info("No simulated fills yet. Realized and open-position P&L are both zero.")
    with st.expander("Orders, holdings and cash"):
        st.dataframe(df[["quantity", "status", "cost", "units", "cash"]])
with ops:
    st.subheader("Risk")
    st.metric("Maximum drawdown", f"{df.drawdown_pct.max():.2f}%")
    st.line_chart(df[["drawdown_pct"]])
    st.write("Policy limits exposure to one long unit. The simulator rejects unaffordable entries.")
with ops:
    st.write("Latest recorded session", df.index[-1])
    with st.expander("Session audit log"):
        st.dataframe(df)
    st.download_button("Download run record", json.dumps(run, indent=2), "replay.json")
with integration:
    st.subheader("Forecast direction at the next session")
    change = (df.close - df.open).shift(-1)
    scored = change.notna() & df.score.ne(0) & change.ne(0)
    timely = ~df.status.shift(-1).fillna("").str.startswith("skipped:")
    scored &= timely
    count = int(scored.sum())
    accuracy = ((df.score[scored] > 0) == (change[scored] > 0)).mean()
    st.metric("Directional accuracy", f"{accuracy:.1%}" if count else "Unavailable")
    st.caption(f"{count} scored forecasts. Compares the signal with the following open-to-close move. Zero signals, flat outcomes, late or skipped sessions and the final unlabeled session are excluded.")
    mismatch = (df.equity - df.cash - df.units * df.close).abs() > 0.000001
    st.metric("Sessions with accounting differences", int(mismatch.sum()))
    st.metric("Trade ledger reconciliation difference", f"{pnl - sum(t['Net P&L'] for t in trades):.2f}")
    st.caption("INT scores an intraday forecast. OPS may hold overnight, so its realized profit covers a different horizon.")
    st.caption("Replay diagnostics only. Independent walk-forward and holdout evaluation are pending.")
