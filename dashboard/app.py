from pathlib import Path
import json
import sys

import pandas as pd
import plotly.express as px
import streamlit as st

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from views import BASE, historical, label, operations

st.set_page_config(page_title="Alpaca Research Desk",layout="wide")
studies={p.parent.name:p.parent for p in sorted((HERE/"studies").glob("*/study.json"))}
if not studies:
    st.error("No published research results are available.")
    st.stop()
names={"original":"Five-minute allocation","short":"Lower-frequency exposure"}
names.update({f"round-{i}":f"Selection round {i}" for i in (1,2,3)})
order=[s for s in ["round-3","round-2","round-1","short","original"] if s in studies]
study=st.sidebar.selectbox("Study",order,format_func=lambda s:names.get(s,s))
folder=studies[study]
meta=json.loads((folder/"study.json").read_text())
config=meta["config"]
pages=["Research overview","Historical replay","OPS · Daily P&L","Training","Data & protocol"]
if (folder/"gate-review.csv").exists():
    pages.append("Strategy review")
pages.append("Training loop hub")
page=st.sidebar.radio("Workspace",pages,index=pages.index("Training loop hub") if st.query_params.get("workspace")=="training" else 0)
if page=="Training loop hub":
    from training_hub import show
    show(HERE.parent)
    st.stop()
split=st.sidebar.selectbox("Evaluation partition",[s for s in ("validation","test") if (folder/f"{s}.csv").exists()])
factor=st.sidebar.radio("Slippage multiplier",[1,2],format_func=lambda v:f"{v}×",horizontal=True)
df=pd.read_csv(folder/f"{split}.csv")
subset=df[df.factor==factor]
st.sidebar.caption(f"Alpaca {meta['feed'].upper()} · 5-minute regular-session bars · $10,000 per portfolio")
st.title("Alpaca Research Desk")
st.caption(f"{names[study]}  /  {split.capitalize()}  /  {factor}× slippage")

if page=="Strategy review":
    st.markdown((HERE.parent/"docs/STRATEGY_REVIEW.md").read_text())
    controls=pd.read_csv(folder/"gate-review.csv")
    st.subheader("Validation controls by window")
    st.caption("The slippage selector applies to this table. The review above reports the original study at standard costs.")
    st.dataframe(controls[controls.factor==factor],hide_index=True)
elif page=="Historical replay":
    historical(folder,split,subset,meta,factor)
elif page.startswith("OPS"):
    operations(folder,split,subset,factor)
elif page=="Training":
    st.header("Learning curves")
    training=pd.read_csv(folder/"training.csv")
    bot=st.selectbox("Policy",config["bots"],format_func=label)
    selected=training[training.bot==bot].copy()
    selected["seed"]=selected.seed.astype(str)
    reward_unit="reward points" if "gamma" in config else "log return"
    for col,title in [("rolling_reward",f"Mean episode reward ({reward_unit})"),("loss","DQN training loss")]:
        fig=px.line(selected.dropna(subset=[col]),x="step",y=col,color="seed",labels={"step":"Decision steps",col:title},title=title)
        st.plotly_chart(fig,width="stretch")
    st.subheader("Experiment log")
    st.dataframe(pd.read_json(folder/"events.json"),hide_index=True)
elif page=="Data & protocol":
    st.header("Coverage and execution assumptions")
    st.write(" · ".join(meta["symbols"]))
    st.dataframe(pd.DataFrame(meta["splits"]).T[["start","end","sha256"]])
    st.write("Completed bars supply signals. Backtrader fills at the next open with whole shares and marks remaining holdings at each close.")
    st.table(pd.DataFrame([config["costs"]],index=["Basis points"]))
    st.write("Each strategy must beat the highest-median validation baseline at standard and doubled slippage. Rank by median paired excess after taking the median seed within each window.")
    if "gamma" in config:
        st.write("Reward is 100 times the net portfolio log return per decision. The discount factor is 1, so episode rewards sum to 100 times the final log return. A flat portfolio earns zero points.")
        st.dataframe(pd.DataFrame([(label(b),v) for b,v in meta.get("strategies",{}).items()],
                                  columns=["Strategy","Selection signal"]),hide_index=True)
        st.caption("These rounds repeatedly used the same validation dates. Retention ranks are exploratory and are separate from holdout qualification.")
    if study=="short":
        st.write("Every 65 minutes DQN chooses cash or one rule-selected long. Overnight gate allows SPY in the final session block. Liquidity migration selects the largest increase in dollar-volume share. Auction pressure selects the strongest volume-weighted close location within the bar range.")
        st.caption("The second study reuses validation dates explored in the first study. Its validation is exploratory.")
    st.subheader("Sessions excluded for incomplete bars")
    st.dataframe(pd.DataFrame(meta["gaps"].items(),columns=["Session","Missing timestamps"]),hide_index=True)
    st.caption("A missing symbol at a scheduled timestamp excludes the entire session. Only consecutive complete sessions form windows.")
else:
    st.header("Strategy evidence")
    windows=subset.groupby(["bot","window"]).net.median().unstack("bot")
    baseline=windows[list(BASE)].median().idxmax()
    finalists=meta["selection"]["finalists"]
    cols=st.columns(4)
    for c,k,v in zip(cols,["RL strategies","Non-overlapping windows","Seeds per training strategy","Validation finalists"],
                     [len(config["bots"]),len(windows),len(config["seeds"]),len(finalists)]):
        c.metric(k,v)
    if "roster" in meta:
        st.write("Retained strategies: "+", ".join(label(b) for b in meta["roster"]["active"]))
        with st.expander("Selection ranking and retired strategies"):
            st.dataframe(pd.read_csv(folder/"ranking.csv"),hide_index=True)
    if meta["selection"].get("intermediate"):
        st.caption("Intermediate selection round. The holdout was reserved for the final round.")
    elif finalists:
        st.write("Frozen finalists: "+", ".join(label(f["bot"]) for f in finalists))
    else:
        st.write("No strategy cleared the validation rule. The final holdout stayed locked.")
    st.caption("Each point represents one ten-session window. Each strategy’s point is the median across seeds. Four windows give limited evidence about performance in other periods." if len(windows)==4 else "Each point represents a ten-session window, using the median across available seeds.")
    choice=st.selectbox("Compare returns with",["Absolute net return",*BASE],format_func=lambda b:label(b) if b in BASE else b)
    values=windows if choice not in BASE else windows.sub(windows[choice],axis=0)
    plot=values.mul(100).rename(columns=label).rename_axis(columns="Strategy").stack().rename("Return (%)").reset_index()
    order=values.median().sort_values().index.map(label).tolist()
    fig=px.strip(plot,x="Return (%)",y="Strategy",color="window",orientation="h",hover_data=["window"],
                 category_orders={"Strategy":order[::-1]},stripmode="overlay")
    fig.add_vline(x=0,line_color="gray",line_dash="dot")
    fig.update_layout(height=max(320,len(order)*30),margin=dict(t=10,b=0),legend_title="Window starts")
    st.plotly_chart(fig,width="stretch")
    stats=pd.DataFrame({"Median":values.median(),"25th percentile":values.quantile(.25),"75th percentile":values.quantile(.75),
                        "Worst window":values.min(),"Median turnover":subset.groupby("bot").turnover.median()})
    stats.index=stats.index.map(label)
    st.dataframe(stats.sort_values("Median",ascending=False).style.format({k:"{:.2%}" for k in stats.columns[:-1]}|{"Median turnover":"{:.2f}×"}),width="stretch")
    st.caption(f"Highest-median baseline in this partition: {label(baseline)}. Turnover is total traded notional divided by starting capital.")
    with st.expander("Seed-level results, drawdown and risk"):
        st.caption("Annualized Sharpe is unreliable over ten trading sessions. Win rate uses closed trades.")
        st.dataframe(subset,hide_index=True)
        st.download_button("Download results",subset.to_csv(index=False),file_name=f"{study}-{split}.csv")
